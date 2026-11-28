"""
PolicyBridge AI — Documents API
POST   /api/v1/documents                   Upload document + metadata
GET    /api/v1/documents                   List documents (paginated, filtered)
GET    /api/v1/documents/{id}              Document detail
GET    /api/v1/documents/{id}/pages        Extracted pages
GET    /api/v1/documents/{id}/download     Download original PDF
POST   /api/v1/documents/{id}/extract      Trigger extraction
DELETE /api/v1/documents/{id}             Delete document (admin only)
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query, BackgroundTasks
from fastapi.responses import Response
from sqlalchemy.orm import Session
from datetime import date

from app.db.session import get_db
from app.models.models import PolicyDocument, DocumentPage, DocumentChunk, AuditLog, BarrierFinding, PolicyRequirement, Analysis
from app.schemas.schemas import DocumentResponse, DocumentListItem, PageResponse
from app.core.permissions import require_analyst_or_above, require_admin, require_any_role, UserRole
from app.core.access import assert_document_access, REVIEWABLE_STATUSES
from app.services.document_service import validate_pdf_file, compute_file_hash, save_file, read_file_content, read_file, delete_file
from app.services.embedding_service import delete_document_chunks
from app.services.extraction_service import extract_pages, get_page_count
from app.services.audit_service import audit_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    # PDF file
    file: UploadFile = File(...),
    # Metadata fields
    title: str = Form(...),
    department: Optional[str] = Form(None),
    jurisdiction: str = Form("central"),
    state_region: Optional[str] = Form(None),
    domain: Optional[str] = Form(None),
    document_type: str = Form("other"),
    publication_date: Optional[str] = Form(None),
    effective_date: Optional[str] = Form(None),
    source_url: Optional[str] = Form(None),
    background_tasks: BackgroundTasks = None,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    content = await file.read()
    validate_pdf_file(file, content)

    file_hash = compute_file_hash(content)

    # Duplicate check
    existing = db.query(PolicyDocument).filter(PolicyDocument.file_hash == file_hash).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A document with identical content already exists (ID: {existing.id}). Upload a different file.",
        )

    # Save file — disk on SQLite (local dev), returns a key; DB bytes set below
    storage_key = save_file(content, file.filename or "document.pdf")

    # Parse dates safely
    pub_date = None
    eff_date = None
    try:
        if publication_date:
            pub_date = date.fromisoformat(publication_date)
        if effective_date:
            eff_date = date.fromisoformat(effective_date)
    except ValueError:
        pass

    doc = PolicyDocument(
        title=title,
        department=department,
        jurisdiction=jurisdiction,
        state_region=state_region,
        domain=domain,
        document_type=document_type,
        publication_date=pub_date,
        effective_date=eff_date,
        source_url=source_url,
        file_storage_key=storage_key,
        file_content=content,          # store PDF bytes in DB (Postgres) for persistence
        file_hash=file_hash,
        file_name=file.filename or "document.pdf",
        file_size_bytes=len(content),
        uploaded_by=payload.get("sub"),
        processing_status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Trigger extraction immediately
    _run_extraction(db, doc, content)

    db.refresh(doc)

    # Automatically launch AI extraction & barrier analysis so admin doesn't need manual steps
    from app.core.config import settings
    from app.models.models import Analysis
    from app.api.v1.analysis import _run_analysis_background

    latest_analysis_id = None
    if settings.llm_configured:
        try:
            analysis = Analysis(
                document_id=doc.id,
                initiated_by=payload.get("sub"),
                status="pending",
                stage_details={"stage": "Extracting requirements & assessing policy barriers"},
            )
            db.add(analysis)
            db.commit()
            db.refresh(analysis)
            latest_analysis_id = analysis.id
            if background_tasks:
                background_tasks.add_task(_run_analysis_background, analysis.id)
            else:
                import threading
                threading.Thread(target=_run_analysis_background, args=(analysis.id,), daemon=True).start()
            logger.info(f"Auto-launched AI analysis {analysis.id} for document {doc.id}")
        except Exception as err:
            logger.error(f"Could not auto-start analysis for document {doc.id}: {err}")

    audit_service.log(
        db, action="document_uploaded", user_id=payload.get("sub"),
        entity_type="document", entity_id=doc.id,
        metadata={"title": title, "file_name": file.filename, "size_bytes": len(content)},
    )
    # Attach dynamically so response schema passes it to frontend
    setattr(doc, "latest_analysis_id", latest_analysis_id)
    return doc


def _run_extraction(db: Session, doc: PolicyDocument, content: bytes) -> None:
    """Run PyMuPDF extraction and store pages in DB."""
    doc.processing_status = "extracting"
    db.commit()

    try:
        pages = extract_pages(content)
        warnings = [p["extraction_warning"] for p in pages if p["extraction_warning"]]

        # Store pages
        for p in pages:
            page = DocumentPage(
                document_id=doc.id,
                page_number=p["page_number"],
                extracted_text=p["text"],
                extraction_method=p["extraction_method"],
                extraction_quality=p["extraction_quality"],
                extraction_warning=p["extraction_warning"],
                char_count=p["char_count"],
            )
            db.add(page)

        doc.total_pages = len(pages)
        doc.extraction_warnings = warnings if warnings else None
        doc.processing_status = "extracted"
        db.commit()
        logger.info(f"Extraction complete for document {doc.id}: {len(pages)} pages")
    except Exception as e:
        logger.error(f"Extraction failed for document {doc.id}: {e}")
        doc.processing_status = "failed"
        doc.extraction_warnings = [str(e)]
        db.commit()


@router.get("", response_model=list)
def list_documents(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    domain: Optional[str] = Query(None),
    jurisdiction: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    query = db.query(PolicyDocument)
    role = payload.get("role")
    user_id = payload.get("sub")

    if role == UserRole.ANALYST:
        query = query.filter(PolicyDocument.uploaded_by == user_id)
    elif role == UserRole.REVIEWER:
        query = query.filter(
            PolicyDocument.id.in_(
                db.query(PolicyRequirement.document_id)
                .join(BarrierFinding, BarrierFinding.requirement_id == PolicyRequirement.id)
                .filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))
            )
        )

    if search:
        query = query.filter(
            PolicyDocument.title.ilike(f"%{search}%") |
            PolicyDocument.department.ilike(f"%{search}%")
        )
    if domain:
        query = query.filter(PolicyDocument.domain.ilike(f"%{domain}%"))
    if jurisdiction:
        query = query.filter(PolicyDocument.jurisdiction == jurisdiction)
    if status_filter:
        query = query.filter(PolicyDocument.processing_status == status_filter)

    total = query.count()
    docs = query.order_by(PolicyDocument.created_at.desc()).offset(skip).limit(limit).all()

    return [
        {
            "id": d.id,
            "title": d.title,
            "department": d.department,
            "domain": d.domain,
            "jurisdiction": d.jurisdiction,
            "document_type": d.document_type,
            "processing_status": d.processing_status,
            "is_published": bool(d.is_published),
            "total_pages": d.total_pages,
            "file_name": d.file_name,
            "uploader": {"id": d.uploader.id, "name": d.uploader.name, "email": d.uploader.email, "role": d.uploader.role} if d.uploader else None,
            "created_at": d.created_at.isoformat(),
            "total": total,
        }
        for d in docs
    ]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    assert_document_access(db, doc, payload)
    return doc


@router.get("/{document_id}/pages")
def get_document_pages(
    document_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    assert_document_access(db, doc, payload)

    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    return [
        {
            "id": p.id,
            "page_number": p.page_number,
            "extracted_text": p.extracted_text,
            "extraction_quality": p.extraction_quality,
            "extraction_warning": p.extraction_warning,
            "char_count": p.char_count,
            "extraction_method": p.extraction_method,
        }
        for p in pages
    ]


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    assert_document_access(db, doc, payload)

    content = read_file_content(doc.file_storage_key, doc.file_content)
    audit_service.log(
        db, action="document_downloaded", user_id=payload.get("sub"),
        entity_type="document", entity_id=document_id,
    )
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{doc.file_name}"'},
    )


@router.post("/{document_id}/extract")
def re_extract_document(
    document_id: str,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    assert_document_access(db, doc, payload, write=True)

    # Clear existing pages
    db.query(DocumentPage).filter(DocumentPage.document_id == document_id).delete()
    db.commit()

    content = read_file_content(doc.file_storage_key, doc.file_content)
    _run_extraction(db, doc, content)
    db.refresh(doc)

    audit_service.log(
        db, action="document_re_extracted", user_id=payload.get("sub"),
        entity_type="document", entity_id=document_id,
    )
    return {"message": "Re-extraction complete", "status": doc.processing_status, "total_pages": doc.total_pages}


@router.post("/{document_id}/publish")
@router.patch("/{document_id}/publish")
def toggle_publish_document(
    document_id: str,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Admin-only endpoint: directly publish or unpublish a policy document to the Citizen Portal.
    When published, auto-approves all findings so citizens can immediately view the findings guide.
    Accepts either document_id or analysis_id for seamless flexibility.
    """
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        # Fallback: check if document_id is actually an analysis_id
        analysis = db.query(Analysis).filter(Analysis.id == document_id).first()
        if analysis:
            doc = db.query(PolicyDocument).filter(PolicyDocument.id == analysis.document_id).first()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    doc.is_published = not bool(doc.is_published)

    if doc.is_published:
        findings = (
            db.query(BarrierFinding)
            .join(PolicyRequirement, BarrierFinding.requirement_id == PolicyRequirement.id)
            .filter(PolicyRequirement.document_id == doc.id)
            .all()
        )
        for f in findings:
            f.review_status = "approved"

    db.commit()
    db.refresh(doc)

    action = "document_published" if doc.is_published else "document_unpublished"
    audit_service.log(
        db,
        action=action,
        user_id=payload.get("sub"),
        entity_type="document",
        entity_id=doc.id,
        metadata={"title": doc.title, "is_published": doc.is_published},
    )
    return {
        "id": doc.id,
        "is_published": doc.is_published,
        "message": (
            "Policy is now published to the Citizen Portal!"
            if doc.is_published
            else "Policy has been unpublished from the Citizen Portal."
        ),
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    storage_key = doc.file_storage_key
    db.delete(doc)
    db.commit()
    delete_file(storage_key)
    delete_document_chunks(document_id)

    audit_service.log(
        db, action="document_deleted", user_id=payload.get("sub"),
        entity_type="document", entity_id=document_id,
        metadata={"title": doc.title},
    )
