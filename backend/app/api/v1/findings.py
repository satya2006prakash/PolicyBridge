"""
PolicyBridge AI — Findings API
GET   /api/v1/findings                               List all findings
GET   /api/v1/findings/{finding_id}                 Finding detail with evidence + recommendation
PATCH /api/v1/findings/{finding_id}                 Edit draft finding
POST  /api/v1/findings/{finding_id}/submit-review   Submit for review
POST  /api/v1/findings/{finding_id}/regenerate      Request regeneration
GET   /api/v1/findings/{finding_id}/evidence        Evidence references
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.models.models import BarrierFinding, PolicyRequirement, PolicyDocument, EvidenceReference, Recommendation
from app.schemas.schemas import FindingUpdate, RecommendationUpdate
from app.core.permissions import require_analyst_or_above, require_any_role, UserRole
from app.core.access import assert_finding_access, REVIEWABLE_STATUSES
from app.services.audit_service import audit_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/findings", tags=["Findings"])


def _finding_to_dict(f: BarrierFinding) -> dict:
    return {
        "id": f.id,
        "requirement_id": f.requirement_id,
        "analysis_id": f.analysis_id,
        "category": f.category,
        "title": f.title,
        "explanation": f.explanation,
        "affected_groups_json": f.affected_groups_json,
        "impact_text": f.impact_text,
        "policy_objective": f.policy_objective,
        "uncertainties": f.uncertainties,
        "confidence_score": f.confidence_score,
        "confidence_label": f.confidence_label,
        "confidence_explanation": f.confidence_explanation,
        "evidence_status": f.evidence_status,
        "review_status": f.review_status,
        "created_at": f.created_at.isoformat(),
        "updated_at": f.updated_at.isoformat(),
        "evidence_references": [
            {
                "id": e.id,
                "document_id": e.document_id,
                "page_number": e.page_number,
                "quote": e.quote,
                "section_reference": e.section_reference,
                "verification_status": e.verification_status,
            }
            for e in f.evidence_references
        ],
        "recommendation": {
            "id": f.recommendation.id,
            "proposal": f.recommendation.proposal,
            "rationale": f.recommendation.rationale,
            "expected_benefit": f.recommendation.expected_benefit,
            "affected_groups": f.recommendation.affected_groups,
            "policy_objective_preserved": f.recommendation.policy_objective_preserved,
            "safeguards_json": f.recommendation.safeguards_json,
            "risks_json": f.recommendation.risks_json,
            "evidence_limitations": f.recommendation.evidence_limitations,
            "status": f.recommendation.status,
        } if f.recommendation else None,
        "requirement": {
            "id": f.requirement.id,
            "title": f.requirement.title,
            "requirement_text": f.requirement.requirement_text,
            "page_number": f.requirement.page_number,
            "section_reference": f.requirement.section_reference,
            "evidence_quote": f.requirement.evidence_quote,
        } if f.requirement else None,
    }


@router.get("")
def list_findings(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    category: Optional[str] = Query(None),
    confidence: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None),
    document_id: Optional[str] = Query(None),
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    query = db.query(BarrierFinding).join(PolicyRequirement)

    role = payload.get("role")
    user_id = payload.get("sub")
    if role == UserRole.ANALYST:
        query = query.join(PolicyDocument).filter(PolicyDocument.uploaded_by == user_id)
    elif role == UserRole.REVIEWER:
        query = query.filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))

    if category:
        query = query.filter(BarrierFinding.category == category)
    if confidence:
        query = query.filter(BarrierFinding.confidence_label == confidence)
    if review_status:
        query = query.filter(BarrierFinding.review_status == review_status)
    if document_id:
        query = query.filter(PolicyRequirement.document_id == document_id)

    total = query.count()
    findings = query.order_by(BarrierFinding.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "items": [_finding_to_dict(f) for f in findings],
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
    }


@router.get("/{finding_id}")
def get_finding(
    finding_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)
    return _finding_to_dict(f)


@router.patch("/{finding_id}")
def update_finding(
    finding_id: str,
    body: FindingUpdate,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    if f.review_status not in ("draft", "changes_requested"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot edit a finding with status '{f.review_status}'. Only draft or changes_requested findings can be edited.",
        )

    old_values = {}
    if body.title is not None:
        old_values["title"] = f.title
        f.title = body.title
    if body.explanation is not None:
        old_values["explanation"] = f.explanation[:100]
        f.explanation = body.explanation
    if body.impact_text is not None:
        f.impact_text = body.impact_text
    if body.confidence_label is not None:
        old_values["confidence_label"] = f.confidence_label
        f.confidence_label = body.confidence_label

    db.commit()
    db.refresh(f)

    audit_service.log(
        db, action="finding_edited", user_id=payload.get("sub"),
        entity_type="finding", entity_id=finding_id,
        metadata={"changes": old_values},
    )
    return _finding_to_dict(f)


@router.post("/{finding_id}/submit-review")
def submit_for_review(
    finding_id: str,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    if f.review_status not in ("draft", "changes_requested"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Finding is already '{f.review_status}'. Cannot submit for review.",
        )

    f.review_status = "pending_review"
    db.commit()

    audit_service.log(
        db, action="finding_submitted_for_review", user_id=payload.get("sub"),
        entity_type="finding", entity_id=finding_id,
    )
    return {"message": "Finding submitted for review", "review_status": f.review_status}


@router.post("/{finding_id}/regenerate")
def request_regeneration(
    finding_id: str,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    """Mark finding for regeneration. Actual regeneration must be triggered by a new analysis run."""
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    audit_service.log(
        db, action="finding_regeneration_requested", user_id=payload.get("sub"),
        entity_type="finding", entity_id=finding_id,
    )
    return {"message": "Regeneration request logged. Run a new analysis to regenerate findings."}


@router.get("/{finding_id}/evidence")
def get_finding_evidence(
    finding_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    return [
        {
            "id": e.id,
            "document_id": e.document_id,
            "page_number": e.page_number,
            "quote": e.quote,
            "section_reference": e.section_reference,
            "verification_status": e.verification_status,
        }
        for e in f.evidence_references
    ]


@router.post("/{finding_id}/mark-insufficient")
def mark_insufficient_evidence(
    finding_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    """Mark a finding as having insufficient source evidence."""
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    previous_status = f.evidence_status
    f.evidence_status = "insufficient"
    db.commit()
    db.refresh(f)

    audit_service.log(
        db,
        action="finding_marked_insufficient_evidence",
        user_id=payload.get("sub"),
        entity_type="finding",
        entity_id=finding_id,
        metadata={"previous_evidence_status": previous_status, "new_evidence_status": "insufficient"},
    )
    return {"message": "Finding marked as insufficient evidence", "evidence_status": f.evidence_status}


@router.patch("/{finding_id}/recommendation")
def update_recommendation(
    finding_id: str,
    body: RecommendationUpdate,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    """Allow analysts (on drafts) or reviewers/admins (on reviewable findings) to edit proposed recommendations."""
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    role = payload.get("role")
    if role == UserRole.ANALYST and f.review_status not in ("draft", "changes_requested"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Analysts can only edit recommendations on draft or changes_requested findings.",
        )
    if role == UserRole.REVIEWER and f.review_status not in ("pending_review", "changes_requested"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Reviewers can only edit recommendations while pending review.",
        )

    rec = f.recommendation
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No recommendation exists for this finding")

    previous_values = {}
    new_values = {}
    for field in (
        "proposal", "rationale", "expected_benefit",
        "policy_objective_preserved", "safeguards_json", "risks_json", "evidence_limitations",
    ):
        val = getattr(body, field)
        if val is not None:
            previous_values[field] = getattr(rec, field)
            new_values[field] = val
            setattr(rec, field, val)

    db.commit()
    db.refresh(f)

    audit_service.log(
        db,
        action="recommendation_edited",
        user_id=payload.get("sub"),
        entity_type="recommendation",
        entity_id=rec.id,
        metadata={"finding_id": finding_id, "previous_values": previous_values, "new_values": new_values},
    )
    return _finding_to_dict(f)
