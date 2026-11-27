"""
PolicyBridge AI — Reviews API
GET  /api/v1/reviews/queue                        Pending review items
POST /api/v1/findings/{finding_id}/review         Submit review decision
GET  /api/v1/findings/{finding_id}/review-history  Review history
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.models import BarrierFinding, Review, Recommendation
from app.schemas.schemas import ReviewCreate
from app.core.permissions import require_reviewer_or_above, require_any_role
from app.core.access import assert_finding_access
from app.services.audit_service import audit_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Reviews"])


@router.get("/reviews/queue")
def get_review_queue(
    payload: dict = Depends(require_reviewer_or_above),
    db: Session = Depends(get_db),
):
    findings = (
        db.query(BarrierFinding)
        .filter(BarrierFinding.review_status == "pending_review")
        .order_by(BarrierFinding.created_at.asc())
        .all()
    )
    return [
        {
            "id": f.id,
            "category": f.category,
            "title": f.title,
            "confidence_label": f.confidence_label,
            "evidence_status": f.evidence_status,
            "review_status": f.review_status,
            "created_at": f.created_at.isoformat(),
            "requirement": {
                "title": f.requirement.title,
                "page_number": f.requirement.page_number,
            } if f.requirement else None,
        }
        for f in findings
    ]


@router.post("/findings/{finding_id}/review")
def review_finding(
    finding_id: str,
    body: ReviewCreate,
    payload: dict = Depends(require_reviewer_or_above),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    if f.review_status != "pending_review":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Finding is not pending review. Current status: '{f.review_status}'.",
        )

    previous_status = f.review_status

    # Update finding status
    if body.decision == "approve":
        f.review_status = "approved"
        if f.recommendation:
            f.recommendation.status = "approved"
    elif body.decision == "reject":
        f.review_status = "rejected"
        if f.recommendation:
            f.recommendation.status = "rejected"
    elif body.decision == "request_changes":
        f.review_status = "changes_requested"

    # Create review record
    review = Review(
        finding_id=finding_id,
        reviewer_id=payload.get("sub"),
        decision=body.decision,
        comment=body.comment,
        previous_status=previous_status,
    )
    db.add(review)
    db.commit()
    db.refresh(f)

    decision_actions = {
        "approve": "finding_approved",
        "reject": "finding_rejected",
        "request_changes": "finding_changes_requested",
    }
    audit_service.log(
        db,
        action=decision_actions[body.decision],
        user_id=payload.get("sub"),
        entity_type="finding",
        entity_id=finding_id,
        metadata={
            "decision": body.decision,
            "previous_status": previous_status,
            "new_status": f.review_status,
            "has_comment": bool(body.comment),
        },
    )

    return {
        "message": f"Finding {body.decision}d successfully",
        "review_status": f.review_status,
        "review_id": review.id,
    }


@router.get("/findings/{finding_id}/review-history")
def get_review_history(
    finding_id: str,
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    f = db.query(BarrierFinding).filter(BarrierFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    assert_finding_access(db, f, payload)

    reviews = (
        db.query(Review)
        .filter(Review.finding_id == finding_id)
        .order_by(Review.created_at.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "decision": r.decision,
            "comment": r.comment,
            "previous_status": r.previous_status,
            "reviewer": {
                "id": r.reviewer.id,
                "name": r.reviewer.name,
                "role": r.reviewer.role,
            } if r.reviewer else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in reviews
    ]
