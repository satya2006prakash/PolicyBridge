"""
PolicyBridge AI — Pydantic Schemas
Request/response models for all API endpoints.
"""
from datetime import datetime, date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator


# ---------------------------------------------------------------------------
# Base helpers
# ---------------------------------------------------------------------------

class TimestampMixin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    created_at: datetime


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    name: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "analyst"

    @field_validator("role")
    @classmethod
    def valid_role(cls, v):
        if v not in ("admin", "analyst", "reviewer"):
            raise ValueError("Role must be admin, analyst, or reviewer")
        return v

    @field_validator("password")
    @classmethod
    def password_strength(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None

    @field_validator("role")
    @classmethod
    def valid_role(cls, v):
        if v is not None and v not in ("admin", "analyst", "reviewer"):
            raise ValueError("Role must be admin, analyst, or reviewer")
        return v


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserSummary(BaseModel):
    id: str
    name: str
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

class DocumentCreate(BaseModel):
    title: str
    department: Optional[str] = None
    jurisdiction: str = "central"
    state_region: Optional[str] = None
    domain: Optional[str] = None
    document_type: str = "other"
    publication_date: Optional[date] = None
    effective_date: Optional[date] = None
    source_url: Optional[str] = None

    @field_validator("jurisdiction")
    @classmethod
    def valid_jurisdiction(cls, v):
        if v not in ("central", "state", "district", "other"):
            raise ValueError("Invalid jurisdiction")
        return v

    @field_validator("document_type")
    @classmethod
    def valid_doc_type(cls, v):
        allowed = ("act", "rules", "scheme_guideline", "circular", "notification", "other")
        if v not in allowed:
            raise ValueError(f"document_type must be one of: {', '.join(allowed)}")
        return v


class DocumentResponse(BaseModel):
    id: str
    title: str
    department: Optional[str]
    jurisdiction: str
    state_region: Optional[str]
    domain: Optional[str]
    document_type: str
    publication_date: Optional[date]
    effective_date: Optional[date]
    source_url: Optional[str]
    file_name: str
    file_size_bytes: Optional[int]
    total_pages: Optional[int]
    is_published: bool = False
    processing_status: str
    latest_analysis_id: Optional[str] = None
    extraction_warnings: Optional[List[Any]]
    uploaded_by: str
    uploader: Optional[UserSummary]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentListItem(BaseModel):
    id: str
    title: str
    department: Optional[str]
    domain: Optional[str]
    jurisdiction: str
    document_type: str
    processing_status: str
    is_published: bool = False
    total_pages: Optional[int]
    file_name: str
    uploader: Optional[UserSummary]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Document Pages
# ---------------------------------------------------------------------------

class PageResponse(BaseModel):
    id: str
    page_number: int
    extracted_text: Optional[str]
    extraction_quality: str
    extraction_warning: Optional[str]
    char_count: int
    extraction_method: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

class AnalysisStartResponse(BaseModel):
    analysis_id: str
    status: str
    message: str


class AnalysisStatusResponse(BaseModel):
    id: str
    document_id: str
    status: str
    stage_details: Optional[Dict[str, Any]]
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Policy Requirements
# ---------------------------------------------------------------------------

class RequirementResponse(BaseModel):
    id: str
    document_id: str
    title: str
    requirement_text: str
    requirement_type: str
    mandatory_status: str
    page_number: Optional[int]
    section_reference: Optional[str]
    evidence_quote: Optional[str]
    extraction_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Evidence References
# ---------------------------------------------------------------------------

class EvidenceReferenceResponse(BaseModel):
    id: str
    document_id: str
    page_number: int
    quote: str
    section_reference: Optional[str]
    verification_status: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

class RecommendationResponse(BaseModel):
    id: str
    proposal: str
    rationale: Optional[str]
    expected_benefit: Optional[str]
    affected_groups: Optional[List[Any]]
    policy_objective_preserved: Optional[str]
    safeguards_json: Optional[List[Any]]
    risks_json: Optional[List[Any]]
    evidence_limitations: Optional[str]
    status: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Barrier Findings
# ---------------------------------------------------------------------------

class FindingUpdate(BaseModel):
    title: Optional[str] = None
    explanation: Optional[str] = None
    impact_text: Optional[str] = None
    confidence_label: Optional[str] = None

    @field_validator("confidence_label")
    @classmethod
    def valid_confidence(cls, v):
        if v is not None and v not in ("low", "medium", "high"):
            raise ValueError("confidence_label must be low, medium, or high")
        return v


class RecommendationUpdate(BaseModel):
    proposal: Optional[str] = None
    rationale: Optional[str] = None
    expected_benefit: Optional[str] = None
    policy_objective_preserved: Optional[str] = None
    safeguards_json: Optional[List[str]] = None
    risks_json: Optional[List[str]] = None
    evidence_limitations: Optional[str] = None


class FindingResponse(BaseModel):
    id: str
    requirement_id: str
    analysis_id: Optional[str]
    category: str
    title: str
    explanation: str
    affected_groups_json: Optional[List[Any]]
    impact_text: Optional[str]
    policy_objective: Optional[str]
    confidence_score: Optional[float]
    confidence_label: str
    confidence_explanation: Optional[str]
    evidence_status: str
    review_status: str
    schema_version: str
    created_by: str
    created_at: datetime
    updated_at: datetime
    evidence_references: List[EvidenceReferenceResponse] = []
    recommendation: Optional[RecommendationResponse] = None

    model_config = ConfigDict(from_attributes=True)


class FindingListItem(BaseModel):
    id: str
    category: str
    title: str
    confidence_label: str
    evidence_status: str
    review_status: str
    created_at: datetime
    requirement_id: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

class ReviewCreate(BaseModel):
    decision: str
    comment: Optional[str] = None

    @field_validator("decision")
    @classmethod
    def valid_decision(cls, v):
        if v not in ("approve", "reject", "request_changes"):
            raise ValueError("decision must be approve, reject, or request_changes")
        return v

    @model_validator(mode="after")
    def comment_required_for_rejection(self):
        if self.decision in ("reject", "request_changes") and not self.comment:
            raise ValueError("A comment is required when rejecting or requesting changes")
        return self


class ReviewResponse(BaseModel):
    id: str
    finding_id: str
    reviewer_id: str
    reviewer: Optional[UserSummary]
    decision: str
    comment: Optional[str]
    previous_status: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class ReportResponse(BaseModel):
    id: str
    analysis_id: str
    report_type: str
    finding_count: int
    approved_finding_count: int
    generated_by: str
    generator: Optional[UserSummary]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Audit Logs
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: str
    user_id: Optional[str]
    user: Optional[UserSummary]
    action: str
    entity_type: Optional[str]
    entity_id: Optional[str]
    metadata_json: Optional[Dict[str, Any]]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardStats(BaseModel):
    total_documents: int
    analyses_completed: int
    potential_barriers_identified: int
    findings_awaiting_review: int
    approved_recommendations: int


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int
