"""
PolicyBridge AI — Resource-level access control helpers (Data Boundaries)
Prevents unauthorised cross-user access to documents, analyses, findings, and reports.
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import UserRole
from app.models.models import (
    PolicyDocument,
    Analysis,
    BarrierFinding,
    PolicyRequirement,
    Report,
)

REVIEWABLE_STATUSES = ("pending_review", "approved", "rejected", "changes_requested")


def reviewer_has_document_access(db: Session, document_id: str) -> bool:
    """A reviewer may access a document if at least one finding on it has entered review."""
    count = (
        db.query(BarrierFinding.id)
        .join(PolicyRequirement, BarrierFinding.requirement_id == PolicyRequirement.id)
        .filter(
            PolicyRequirement.document_id == document_id,
            BarrierFinding.review_status.in_(REVIEWABLE_STATUSES),
        )
        .limit(1)
        .count()
    )
    return count > 0


def assert_document_access(db: Session, doc: PolicyDocument, payload: dict, write: bool = False) -> None:
    """
    Verify the caller is authorised to access the given document.
    - Admin: full read/write access.
    - Analyst: read/write access only to documents they uploaded.
    - Reviewer: read-only access only to documents that have findings submitted for review.
    """
    role = payload.get("role")
    user_id = payload.get("sub")

    if role == UserRole.ADMIN:
        return

    if role == UserRole.ANALYST:
        if doc.uploaded_by != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only access documents you uploaded.",
            )
        return

    if role == UserRole.REVIEWER:
        if write:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Reviewers cannot modify or extract documents.",
            )
        if not reviewer_has_document_access(db, doc.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. No findings from this document are in your review scope.",
            )
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")


def assert_finding_access(db: Session, finding: BarrierFinding, payload: dict) -> None:
    """
    Verify the caller is authorised to view the given finding.
    - Admin: full access.
    - Analyst: only findings belonging to documents they uploaded.
    - Reviewer: only findings that are pending_review, approved, rejected, or changes_requested.
    """
    role = payload.get("role")
    user_id = payload.get("sub")

    if role == UserRole.ADMIN:
        return

    if role == UserRole.ANALYST:
        req = finding.requirement
        if not req or not req.document or req.document.uploaded_by != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only access findings from your own documents.",
            )
        return

    if role == UserRole.REVIEWER:
        if finding.review_status not in REVIEWABLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Draft findings are not visible to reviewers until submitted.",
            )
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
