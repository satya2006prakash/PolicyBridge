"""
PolicyBridge AI — Reports API
POST /api/v1/analyses/{analysis_id}/reports   Generate report
GET  /api/v1/reports                           List reports
GET  /api/v1/reports/{report_id}              Report detail
GET  /api/v1/reports/{report_id}/download     Download PDF
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.models.models import Analysis, PolicyDocument, BarrierFinding, PolicyRequirement, Report
from app.core.permissions import require_any_role, UserRole
from app.core.access import assert_document_access
from app.services.report_service import generate_report_pdf
from app.services.document_service import _get_storage_dir
from app.services.audit_service import audit_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Reports"])


@router.post("/analyses/{analysis_id}/reports", status_code=status.HTTP_201_CREATED)
def generate_report(
    analysis_id: str,
    report_mode: Optional[str] = Query(None, pattern="^(draft|reviewed)$"),
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    if analysis.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Analysis must be completed before generating a report. Current status: {analysis.status}",
        )

    document = db.query(PolicyDocument).filter(PolicyDocument.id == analysis.document_id).first()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    assert_document_access(db, document, payload)

    # Determine report type and enforce RBAC (Section 13: Analysts can generate draft reports; only Admin/Reviewer can generate reviewed reports)
    all_findings = db.query(BarrierFinding).filter(BarrierFinding.analysis_id == analysis_id).all()
    approved_findings = [f for f in all_findings if f.review_status == "approved"]
    pending_count = sum(1 for f in all_findings if f.review_status in ("draft", "pending_review", "changes_requested"))

    role = payload.get("role")
    if report_mode == "reviewed":
        if role == UserRole.ANALYST:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only reviewers or administrators can generate reviewed reports.",
            )
        if not approved_findings:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot generate a reviewed report with zero approved findings.",
            )
        report_type = "reviewed"
    elif report_mode == "draft":
        report_type = "draft"
    else:
        # Auto-select: Analysts always get draft unless Admin/Reviewer and all findings are reviewed
        if role == UserRole.ANALYST or pending_count > 0 or not approved_findings:
            report_type = "draft"
        else:
            report_type = "reviewed"

    # Gather data
    requirements = db.query(PolicyRequirement).filter(PolicyRequirement.analysis_id == analysis_id).all()

    findings_for_report = approved_findings if report_type == "reviewed" else all_findings
    findings_data = []
    for f in findings_for_report:
        findings_data.append({
            "id": f.id,
            "category": f.category,
            "title": f.title,
            "explanation": f.explanation,
            "impact_text": f.impact_text,
            "affected_groups_json": f.affected_groups_json,
            "confidence_label": f.confidence_label,
            "evidence_status": f.evidence_status,
            "review_status": f.review_status,
            "evidence_references": [
                {"page_number": e.page_number, "quote": e.quote}
                for e in f.evidence_references
            ],
            "recommendation": {
                "proposal": f.recommendation.proposal,
                "safeguards_json": f.recommendation.safeguards_json,
                "risks_json": f.recommendation.risks_json,
            } if f.recommendation else None,
            "reviews": [
                {
                    "decision": rev.decision,
                    "comment": rev.comment,
                    "reviewer_name": rev.reviewer.name if rev.reviewer else "Reviewer",
                }
                for rev in f.reviews
            ],
        })

    requirements_data = [
        {
            "title": r.title,
            "requirement_text": r.requirement_text,
            "requirement_type": r.requirement_type,
            "mandatory_status": r.mandatory_status,
            "page_number": r.page_number,
            "section_reference": r.section_reference,
            "evidence_quote": r.evidence_quote,
        }
        for r in requirements
    ]

    document_data = {
        "title": document.title,
        "department": document.department,
        "jurisdiction": document.jurisdiction,
        "domain": document.domain,
        "document_type": document.document_type,
        "total_pages": document.total_pages,
        "extraction_warnings": document.extraction_warnings,
    }

    analysis_data = {
        "id": analysis.id,
        "status": analysis.status,
        "completed_at": analysis.completed_at,
    }

    # Generate PDF
    from app.models.models import User
    generator_user = db.query(User).filter(User.id == payload.get("sub")).first()
    generator_name = generator_user.name if generator_user else "Unknown"

    try:
        pdf_bytes = generate_report_pdf(
            document_data=document_data,
            analysis_data=analysis_data,
            requirements=requirements_data,
            findings=findings_data,
            report_type=report_type,
            generated_by_name=generator_name,
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Report generation failed: {str(e)}")

    # Save report file
    storage_dir = _get_storage_dir()
    from uuid import uuid4
    report_key = f"report_{str(uuid4())}.pdf"
    report_path = storage_dir / report_key
    report_path.write_bytes(pdf_bytes)

    # Save report record
    report = Report(
        analysis_id=analysis_id,
        generated_by=payload.get("sub"),
        report_type=report_type,
        file_storage_key=report_key,
        finding_count=len(all_findings),
        approved_finding_count=sum(1 for f in all_findings if f.review_status == "approved"),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    audit_service.log(
        db, action="report_generated", user_id=payload.get("sub"),
        entity_type="report", entity_id=report.id,
        metadata={"analysis_id": analysis_id, "report_type": report_type},
    )

    return {
        "report_id": report.id,
        "report_type": report_type,
        "finding_count": report.finding_count,
        "approved_finding_count": report.approved_finding_count,
        "message": f"Report generated successfully. Type: {report_type.upper()}",
    }


@router.get("/reports")
def list_reports(
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    role = payload.get("role")
    user_id = payload.get("sub")
    query = db.query(Report).join(Analysis).join(PolicyDocument)
    if role == UserRole.ANALYST:
        query = query.filter(PolicyDocument.uploaded_by == user_id)
    reports = query.order_by(Report.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "analysis_id": r.analysis_id,
            "report_type": r.report_type,
            "finding_count": r.finding_count,
            "approved_finding_count": r.approved_finding_count,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.get("/reports/{report_id}")
def get_report(
    report_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if r.analysis and r.analysis.document:
        assert_document_access(db, r.analysis.document, payload)
    return {
        "id": r.id,
        "analysis_id": r.analysis_id,
        "report_type": r.report_type,
        "finding_count": r.finding_count,
        "approved_finding_count": r.approved_finding_count,
        "created_at": r.created_at.isoformat(),
        "generator": {"id": r.generator.id, "name": r.generator.name} if r.generator else None,
    }


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if r.analysis and r.analysis.document:
        assert_document_access(db, r.analysis.document, payload)

    storage_dir = _get_storage_dir()
    report_path = storage_dir / r.file_storage_key
    if not report_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file not found in storage")

    pdf_bytes = report_path.read_bytes()
    audit_service.log(
        db, action="report_downloaded", user_id=payload.get("sub"),
        entity_type="report", entity_id=report_id,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="policybridge_report_{report_id[:8]}.pdf"'},
    )
