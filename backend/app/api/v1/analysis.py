"""
PolicyBridge AI — Analysis API
POST /api/v1/documents/{document_id}/analysis   Start analysis
GET  /api/v1/analyses/{analysis_id}             Analysis detail
GET  /api/v1/analyses/{analysis_id}/status      Status poll
GET  /api/v1/analyses/{analysis_id}/requirements Requirements list
GET  /api/v1/analyses/{analysis_id}/findings    Findings list
"""
import threading
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db, SessionLocal
from app.models.models import PolicyDocument, Analysis, PolicyRequirement, BarrierFinding
from app.schemas.schemas import AnalysisStartResponse, AnalysisStatusResponse
from app.core.permissions import require_analyst_or_above, require_any_role, require_admin, UserRole
from app.core.access import assert_document_access, REVIEWABLE_STATUSES
from app.core.limiter import limiter
from app.services.audit_service import audit_service
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Analysis"])


@router.post("/documents/{document_id}/analysis", response_model=AnalysisStartResponse, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(settings.rate_limit_analysis)
def start_analysis(
    request: Request,
    document_id: str,
    background_tasks: BackgroundTasks,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    doc = db.query(PolicyDocument).filter(PolicyDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    assert_document_access(db, doc, payload, write=True)

    if doc.processing_status not in ("extracted", "ready"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Document must be fully extracted before analysis. Current status: {doc.processing_status}",
        )

    # Check if analysis already running
    running = db.query(Analysis).filter(
        Analysis.document_id == document_id,
        Analysis.status.in_(["pending", "extracting_requirements", "indexing", "assessing_barriers", "generating_recommendations", "validating"]),
    ).first()
    if running:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An analysis is already running for this document (ID: {running.id})",
        )

    if not settings.llm_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI analysis is not available: LLM API key not configured. Set GEMINI_API_KEY in backend/.env.",
        )

    analysis = Analysis(
        document_id=document_id,
        initiated_by=payload.get("sub"),
        status="pending",
        stage_details={"stage": "Queued for processing"},
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    audit_service.log(
        db, action="analysis_started", user_id=payload.get("sub"),
        entity_type="analysis", entity_id=analysis.id,
        metadata={"document_id": document_id},
    )

    # Run in background thread (for MVP; use Celery in production)
    analysis_id = analysis.id
    background_tasks.add_task(_run_analysis_background, analysis_id)

    return AnalysisStartResponse(
        analysis_id=analysis_id,
        status="pending",
        message="Analysis started. Poll /api/v1/analyses/{analysis_id}/status for progress.",
    )


def _run_analysis_background(analysis_id: str):
    """Run analysis in a background thread with its own DB session."""
    from app.services.analysis_service import run_full_analysis
    db = SessionLocal()
    try:
        run_full_analysis(analysis_id, db)
    except Exception as e:
        logger.error(f"Background analysis {analysis_id} failed: {e}")
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if analysis:
            analysis.status = "failed"
            analysis.error_message = str(e)
            db.commit()
    finally:
        db.close()


@router.get("/analyses/{analysis_id}", response_model=AnalysisStatusResponse)
def get_analysis(
    analysis_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    if analysis.document:
        assert_document_access(db, analysis.document, payload)
    return analysis


@router.get("/analyses/{analysis_id}/status")
def get_analysis_status(
    analysis_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        # Fallback: check if caller passed document_id
        analysis = db.query(Analysis).filter(Analysis.document_id == analysis_id).order_by(Analysis.created_at.desc()).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    if analysis.document:
        assert_document_access(db, analysis.document, payload)
    return {
        "analysis_id": analysis.id,
        "document_id": analysis.document_id,
        "status": analysis.status,
        "is_published": bool(analysis.document.is_published) if analysis.document else False,
        "stage_details": analysis.stage_details,
        "error_message": analysis.error_message,
        "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
    }


@router.post("/analyses/{analysis_id}/publish")
@router.post("/analyses/{analysis_id}/approve-and-publish")
def publish_analysis(
    analysis_id: str,
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Admin-only endpoint: directly approve all findings for an analysis and publish its parent document to the Citizen Portal.
    Also handles if analysis_id is actually a document_id for full cross-compatibility.
    """
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    doc = None
    if analysis:
        doc = db.query(PolicyDocument).filter(PolicyDocument.id == analysis.document_id).first()
    else:
        # Fallback: check if the ID passed was directly a document_id
        doc = db.query(PolicyDocument).filter(PolicyDocument.id == analysis_id).first()
        if doc:
            analysis = db.query(Analysis).filter(Analysis.document_id == doc.id).first()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document or analysis not found")

    doc.is_published = True

    # Auto-approve all findings for this document so citizens can view them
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

    audit_service.log(
        db,
        action="document_published",
        user_id=payload.get("sub"),
        entity_type="document",
        entity_id=doc.id,
        metadata={"title": doc.title, "analysis_id": analysis.id if analysis else None, "is_published": True},
    )

    return {
        "id": doc.id,
        "document_id": doc.id,
        "analysis_id": analysis.id if analysis else None,
        "is_published": True,
        "message": f"Policy '{doc.title}' and all findings approved and published to the Citizen Portal!",
    }


@router.get("/analyses/{analysis_id}/requirements")
def get_analysis_requirements(
    analysis_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    if analysis.document:
        assert_document_access(db, analysis.document, payload)

    requirements = db.query(PolicyRequirement).filter(PolicyRequirement.analysis_id == analysis_id).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "requirement_text": r.requirement_text,
            "requirement_type": r.requirement_type,
            "mandatory_status": r.mandatory_status,
            "page_number": r.page_number,
            "section_reference": r.section_reference,
            "evidence_quote": r.evidence_quote,
            "extraction_status": r.extraction_status,
        }
        for r in requirements
    ]


@router.get("/analyses/{analysis_id}/findings")
def get_analysis_findings(
    analysis_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    if analysis.document:
        assert_document_access(db, analysis.document, payload)

    q = db.query(BarrierFinding).filter(BarrierFinding.analysis_id == analysis_id)
    if payload.get("role") == UserRole.REVIEWER:
        q = q.filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))
    findings = q.all()
    return [
        {
            "id": f.id,
            "category": f.category,
            "title": f.title,
            "confidence_label": f.confidence_label,
            "evidence_status": f.evidence_status,
            "review_status": f.review_status,
            "created_at": f.created_at.isoformat(),
        }
        for f in findings
    ]
