"""
PolicyBridge AI — Dashboard API
GET /api/v1/dashboard/stats          — shared (role-scoped)
GET /api/v1/dashboard/admin-stats    — admin only
GET /api/v1/dashboard/analyst-stats  — analyst only
GET /api/v1/dashboard/reviewer-stats — reviewer only
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.models import PolicyDocument, Analysis, BarrierFinding, PolicyRequirement, User, Review
from app.core.permissions import require_any_role, require_admin, require_analyst_or_above, require_reviewer_or_above, UserRole
from app.core.access import REVIEWABLE_STATUSES

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    role = payload.get("role")
    user_id = payload.get("sub")

    doc_q = db.query(PolicyDocument)
    analysis_q = db.query(Analysis).join(PolicyDocument)
    finding_q = db.query(BarrierFinding).join(PolicyRequirement).join(PolicyDocument)

    if role == UserRole.ANALYST:
        doc_q = doc_q.filter(PolicyDocument.uploaded_by == user_id)
        analysis_q = analysis_q.filter(PolicyDocument.uploaded_by == user_id)
        finding_q = finding_q.filter(PolicyDocument.uploaded_by == user_id)
    elif role == UserRole.REVIEWER:
        doc_q = doc_q.filter(
            PolicyDocument.id.in_(
                db.query(PolicyRequirement.document_id)
                .join(BarrierFinding, BarrierFinding.requirement_id == PolicyRequirement.id)
                .filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))
            )
        )
        finding_q = finding_q.filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))
        analysis_q = analysis_q.filter(
            Analysis.id.in_(
                db.query(BarrierFinding.analysis_id)
                .filter(BarrierFinding.review_status.in_(REVIEWABLE_STATUSES))
            )
        )

    total_documents = doc_q.count()
    analyses_completed = analysis_q.filter(Analysis.status == "completed").count()
    barrier_findings = finding_q.filter(BarrierFinding.category != "none").count()
    findings_awaiting_review = finding_q.filter(
        BarrierFinding.review_status == "pending_review"
    ).count()
    approved_recommendations = finding_q.filter(
        BarrierFinding.review_status == "approved"
    ).count()

    # Recent analyses (last 5)
    recent_analyses = analysis_q.order_by(Analysis.created_at.desc()).limit(5).all()

    return {
        "total_documents": total_documents,
        "analyses_completed": analyses_completed,
        "potential_barriers_identified": barrier_findings,
        "findings_awaiting_review": findings_awaiting_review,
        "approved_recommendations": approved_recommendations,
        "recent_analyses": [
            {
                "id": a.id,
                "document_id": a.document_id,
                "document_title": a.document.title if a.document else "Unknown",
                "status": a.status,
                "created_at": a.created_at.isoformat(),
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in recent_analyses
        ],
    }


@router.get("/admin-stats")
def get_admin_stats(
    payload: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only: full platform metrics."""
    total_users = db.query(User).filter(User.is_active == True).count()
    total_analysts = db.query(User).filter(User.role == "analyst", User.is_active == True).count()
    total_reviewers = db.query(User).filter(User.role == "reviewer", User.is_active == True).count()
    total_admins = db.query(User).filter(User.role == "admin", User.is_active == True).count()
    total_documents = db.query(PolicyDocument).count()
    total_analyses = db.query(Analysis).count()
    analyses_completed = db.query(Analysis).filter(Analysis.status == "completed").count()
    pending_reviews = db.query(BarrierFinding).filter(BarrierFinding.review_status == "pending_review").count()
    approved_findings = db.query(BarrierFinding).filter(BarrierFinding.review_status == "approved").count()
    rejected_findings = db.query(BarrierFinding).filter(BarrierFinding.review_status == "rejected").count()
    changes_requested = db.query(BarrierFinding).filter(BarrierFinding.review_status == "changes_requested").count()
    draft_findings = db.query(BarrierFinding).filter(BarrierFinding.review_status == "draft").count()
    total_findings = db.query(BarrierFinding).count()

    # Recent activity: last 5 analyses with uploader info
    recent_analyses_raw = (
        db.query(Analysis)
        .join(PolicyDocument)
        .order_by(Analysis.created_at.desc())
        .limit(5)
        .all()
    )
    recent_analyses = [
        {
            "id": a.id,
            "document_title": a.document.title if a.document else "Unknown",
            "uploader_name": a.document.uploader.name if a.document and a.document.uploader else "Unknown",
            "status": a.status,
            "created_at": a.created_at.isoformat(),
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in recent_analyses_raw
    ]

    # Recent users (last 5)
    recent_users = (
        db.query(User)
        .order_by(User.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "total_users": total_users,
        "total_analysts": total_analysts,
        "total_reviewers": total_reviewers,
        "total_admins": total_admins,
        "total_documents": total_documents,
        "total_analyses": total_analyses,
        "analyses_completed": analyses_completed,
        "pending_reviews": pending_reviews,
        "approved_findings": approved_findings,
        "rejected_findings": rejected_findings,
        "changes_requested": changes_requested,
        "draft_findings": draft_findings,
        "total_findings": total_findings,
        "recent_analyses": recent_analyses,
        "recent_users": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat(),
            }
            for u in recent_users
        ],
    }


@router.get("/analyst-stats")
def get_analyst_stats(
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    """Analyst: stats scoped to their own uploaded documents."""
    role = payload.get("role")
    user_id = payload.get("sub")

    # Admin sees all, analyst sees own
    if role == UserRole.ADMIN:
        doc_filter = db.query(PolicyDocument)
        analysis_filter = db.query(Analysis).join(PolicyDocument)
        finding_filter = db.query(BarrierFinding).join(PolicyRequirement).join(PolicyDocument)
    else:
        doc_filter = db.query(PolicyDocument).filter(PolicyDocument.uploaded_by == user_id)
        analysis_filter = (
            db.query(Analysis)
            .join(PolicyDocument)
            .filter(PolicyDocument.uploaded_by == user_id)
        )
        finding_filter = (
            db.query(BarrierFinding)
            .join(PolicyRequirement)
            .join(PolicyDocument)
            .filter(PolicyDocument.uploaded_by == user_id)
        )

    my_documents = doc_filter.count()
    total_analyses = analysis_filter.count()
    completed_analyses = analysis_filter.filter(Analysis.status == "completed").count()
    barriers_identified = finding_filter.filter(BarrierFinding.category != "none").count()
    draft_findings = finding_filter.filter(BarrierFinding.review_status == "draft").count()
    submitted_for_review = finding_filter.filter(BarrierFinding.review_status == "pending_review").count()
    approved_findings = finding_filter.filter(BarrierFinding.review_status == "approved").count()
    rejected_findings = finding_filter.filter(BarrierFinding.review_status == "rejected").count()
    changes_requested = finding_filter.filter(BarrierFinding.review_status == "changes_requested").count()

    # Recent analyses (last 5)
    recent_analyses_raw = analysis_filter.order_by(Analysis.created_at.desc()).limit(5).all()

    return {
        "my_documents": my_documents,
        "total_analyses": total_analyses,
        "completed_analyses": completed_analyses,
        "barriers_identified": barriers_identified,
        "draft_findings": draft_findings,
        "submitted_for_review": submitted_for_review,
        "approved_findings": approved_findings,
        "rejected_findings": rejected_findings,
        "changes_requested": changes_requested,
        "recent_analyses": [
            {
                "id": a.id,
                "document_id": a.document_id,
                "document_title": a.document.title if a.document else "Unknown",
                "status": a.status,
                "created_at": a.created_at.isoformat(),
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in recent_analyses_raw
        ],
    }


@router.get("/reviewer-stats")
def get_reviewer_stats(
    payload: dict = Depends(require_reviewer_or_above),
    db: Session = Depends(get_db),
):
    """Reviewer: stats scoped to review queue."""
    role = payload.get("role")
    user_id = payload.get("sub")

    pending_reviews = (
        db.query(BarrierFinding)
        .filter(BarrierFinding.review_status == "pending_review")
        .count()
    )
    approved_findings = (
        db.query(BarrierFinding)
        .filter(BarrierFinding.review_status == "approved")
        .count()
    )
    rejected_findings = (
        db.query(BarrierFinding)
        .filter(BarrierFinding.review_status == "rejected")
        .count()
    )
    changes_requested = (
        db.query(BarrierFinding)
        .filter(BarrierFinding.review_status == "changes_requested")
        .count()
    )

    # Reviews done by this reviewer (or all if admin)
    my_reviews_q = db.query(Review)
    if role != UserRole.ADMIN:
        my_reviews_q = my_reviews_q.filter(Review.reviewer_id == user_id)

    my_reviews_total = my_reviews_q.count()
    my_approved = my_reviews_q.filter(Review.decision == "approve").count()
    my_rejected = my_reviews_q.filter(Review.decision == "reject").count()
    my_changes = my_reviews_q.filter(Review.decision == "request_changes").count()

    # Review queue: top 5 pending findings to review
    queue_findings = (
        db.query(BarrierFinding)
        .join(PolicyRequirement)
        .join(PolicyDocument)
        .filter(BarrierFinding.review_status == "pending_review")
        .order_by(BarrierFinding.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "pending_reviews": pending_reviews,
        "approved_findings": approved_findings,
        "rejected_findings": rejected_findings,
        "changes_requested": changes_requested,
        "my_reviews_total": my_reviews_total,
        "my_approved": my_approved,
        "my_rejected": my_rejected,
        "my_changes": my_changes,
        "review_queue": [
            {
                "id": f.id,
                "title": f.title,
                "category": f.category,
                "confidence_label": f.confidence_label,
                "document_title": f.requirement.document.title if f.requirement and f.requirement.document else "Unknown",
                "created_at": f.created_at.isoformat(),
            }
            for f in queue_findings
        ],
    }
