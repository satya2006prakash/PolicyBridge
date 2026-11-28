"""
PolicyBridge AI — Public Citizen Portal API
Provides read-only access to Expert-Reviewed & Approved policy barrier guides
and allows citizens to report real-world administrative barriers.
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.limiter import limiter
from app.core.permissions import require_analyst_or_above, require_any_role
from app.db.session import get_db
from app.models.models import (
    BarrierFinding,
    CitizenFeedback,
    PolicyDocument,
    PolicyRequirement,
)

router = APIRouter(prefix="/public", tags=["Public Citizen Portal"])

ALLOWED_CATEGORIES = {
    "documentation",
    "eligibility",
    "procedural",
    "information",
    "accessibility",
    "coordination",
    "other",
}


class CitizenFeedbackCreate(BaseModel):
    document_id: Optional[str] = Field(default=None, max_length=36)
    scheme_name: str = Field(..., min_length=2, max_length=300)
    category: str = Field(default="other", max_length=50)
    location: Optional[str] = Field(default=None, max_length=200)
    description: str = Field(..., min_length=10, max_length=2000)


class CitizenFeedbackStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(new|reviewed|addressed)$")


@router.get("/policies")
def list_public_approved_policies(
    q: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None, max_length=50),
    db: Session = Depends(get_db),
):
    """
    Public read-only endpoint: returns policies that have either been directly published
    by an Administrator OR have Expert-Approved findings.
    """
    # 1. Directly published policies by Admin
    published_docs = db.query(PolicyDocument).filter(PolicyDocument.is_published == True).all()

    # 2. Approved findings
    approved_findings_q = (
        db.query(BarrierFinding)
        .join(PolicyRequirement, BarrierFinding.requirement_id == PolicyRequirement.id)
        .join(PolicyDocument, PolicyRequirement.document_id == PolicyDocument.id)
        .filter(
            BarrierFinding.review_status == "approved",
            BarrierFinding.category != "none",
        )
    )
    if category and category in ALLOWED_CATEGORIES:
        approved_findings_q = approved_findings_q.filter(BarrierFinding.category == category)

    findings = approved_findings_q.order_by(BarrierFinding.updated_at.desc()).all()

    docs_map: dict[str, dict] = {}

    # Seed with directly published documents
    for doc in published_docs:
        if isinstance(q, str) and q.strip():
            q_lower = q.strip().lower()
            haystack = f"{doc.title} {doc.department or ''} {doc.domain or ''}".lower()
            if q_lower not in haystack:
                continue
        docs_map[doc.id] = {
            "id": doc.id,
            "title": doc.title,
            "department": doc.department,
            "jurisdiction": doc.jurisdiction,
            "state_region": doc.state_region,
            "domain": doc.domain,
            "document_type": doc.document_type,
            "approved_findings": [],
        }

    # Add findings for approved policies
    for f in findings:
        doc = f.requirement.document if f.requirement else None
        if not doc:
            continue
        if isinstance(q, str) and q.strip():
            q_lower = q.strip().lower()
            haystack = f"{doc.title} {doc.department or ''} {doc.domain or ''} {f.title} {f.explanation}".lower()
            if q_lower not in haystack:
                continue

        if doc.id not in docs_map:
            docs_map[doc.id] = {
                "id": doc.id,
                "title": doc.title,
                "department": doc.department,
                "jurisdiction": doc.jurisdiction,
                "state_region": doc.state_region,
                "domain": doc.domain,
                "document_type": doc.document_type,
                "approved_findings": [],
            }

        verified_evidence = [
            {
                "page_number": ev.page_number,
                "quote": ev.quote,
                "section_reference": ev.section_reference,
            }
            for ev in f.evidence_references
            if ev.verification_status == "verified"
        ]

        docs_map[doc.id]["approved_findings"].append(
            {
                "id": f.id,
                "category": f.category,
                "title": f.title,
                "explanation": f.explanation,
                "impact_text": f.impact_text,
                "affected_groups": f.affected_groups_json or [],
                "recommendation": (
                    {
                        "proposal": f.recommendation.proposal,
                        "expected_benefit": f.recommendation.expected_benefit,
                    }
                    if f.recommendation
                    else None
                ),
                "evidence": verified_evidence[:2],
            }
        )

    policies = list(docs_map.values())
    return {
        "total_policies": len(policies),
        "total_approved_guides": sum(len(p["approved_findings"]) for p in policies),
        "policies": policies,
    }


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def submit_citizen_feedback(
    request: Request,
    body: CitizenFeedbackCreate,
    db: Session = Depends(get_db),
):
    """Public endpoint allowing citizens to report administrative barriers."""
    cat = body.category.strip().lower()
    if cat not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid category. Must be one of: {', '.join(sorted(ALLOWED_CATEGORIES))}",
        )

    doc_id = body.document_id
    if doc_id:
        doc = db.query(PolicyDocument).filter(PolicyDocument.id == doc_id).first()
        if not doc:
            doc_id = None

    entry = CitizenFeedback(
        document_id=doc_id,
        scheme_name=body.scheme_name.strip(),
        category=cat,
        location=body.location.strip() if body.location else None,
        description=body.description.strip(),
        status="new",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    return {
        "id": entry.id,
        "scheme_name": entry.scheme_name,
        "category": entry.category,
        "status": entry.status,
        "created_at": entry.created_at.isoformat(),
        "message": "Thank you. Your barrier report has been recorded for policy analyst review.",
    }


@router.get("/feedback")
def list_citizen_feedback(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    payload: dict = Depends(require_any_role),
    db: Session = Depends(get_db),
):
    """Authenticated internal endpoint for analysts, reviewers, and admins to review citizen reports."""
    q = db.query(CitizenFeedback)
    if status_filter in {"new", "reviewed", "addressed"}:
        q = q.filter(CitizenFeedback.status == status_filter)
    items = q.order_by(CitizenFeedback.created_at.desc()).limit(100).all()
    return {
        "total": len(items),
        "items": [
            {
                "id": item.id,
                "document_id": item.document_id,
                "scheme_name": item.scheme_name,
                "category": item.category,
                "location": item.location,
                "description": item.description,
                "status": item.status,
                "created_at": item.created_at.isoformat(),
            }
            for item in items
        ],
    }


@router.patch("/feedback/{feedback_id}")
def update_citizen_feedback_status(
    feedback_id: str,
    body: CitizenFeedbackStatusUpdate,
    payload: dict = Depends(require_analyst_or_above),
    db: Session = Depends(get_db),
):
    """Allow Analysts and Admins to mark citizen-reported barriers as reviewed or addressed."""
    entry = db.query(CitizenFeedback).filter(CitizenFeedback.id == feedback_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Feedback entry not found")
    entry.status = body.status
    db.commit()
    db.refresh(entry)
    return {
        "id": entry.id,
        "status": entry.status,
    }
