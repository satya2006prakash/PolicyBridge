"""
PolicyBridge AI — SQLAlchemy Database Models
All models use UUIDs as primary keys.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Float, ForeignKey,
    Integer, JSON, LargeBinary, String, Text, Date
)
from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy.dialects.sqlite import TEXT as SQLITE_TEXT


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        Enum("admin", "analyst", "reviewer", name="user_role"),
        nullable=False,
        default="analyst",
    )
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    documents = relationship("PolicyDocument", back_populates="uploader", foreign_keys="PolicyDocument.uploaded_by")
    findings = relationship("BarrierFinding", back_populates="creator", foreign_keys="BarrierFinding.created_by")
    reviews = relationship("Review", back_populates="reviewer")
    audit_logs = relationship("AuditLog", back_populates="user")


# ---------------------------------------------------------------------------
# Policy Documents
# ---------------------------------------------------------------------------

class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id = Column(String(36), primary_key=True, default=new_uuid)
    title = Column(String(500), nullable=False)
    department = Column(String(255), nullable=True)
    jurisdiction = Column(
        Enum("central", "state", "district", "other", name="jurisdiction_type"),
        nullable=False,
        default="central",
    )
    state_region = Column(String(255), nullable=True)
    domain = Column(String(255), nullable=True)
    document_type = Column(
        Enum("act", "rules", "scheme_guideline", "circular", "notification", "other",
             name="document_type_enum"),
        nullable=False,
        default="other",
    )
    publication_date = Column(Date, nullable=True)
    effective_date = Column(Date, nullable=True)
    source_url = Column(String(1000), nullable=True)
    file_storage_key = Column(String(500), nullable=True)   # legacy / local dev path
    file_content = Column(LargeBinary, nullable=True)        # PDF bytes stored in DB (production)
    file_hash = Column(String(64), nullable=False)
    file_name = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, nullable=True)
    total_pages = Column(Integer, nullable=True)
    is_published = Column(Boolean, default=False, nullable=False)
    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    processing_status = Column(
        Enum("uploaded", "extracting", "extracted", "indexing", "ready", "failed",
             name="processing_status_enum"),
        default="uploaded",
        nullable=False,
    )
    extraction_warnings = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    uploader = relationship("User", back_populates="documents", foreign_keys=[uploaded_by])
    pages = relationship("DocumentPage", back_populates="document", cascade="all, delete-orphan")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    requirements = relationship("PolicyRequirement", back_populates="document", cascade="all, delete-orphan")
    analyses = relationship("Analysis", back_populates="document", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Document Pages
# ---------------------------------------------------------------------------

class DocumentPage(Base):
    __tablename__ = "document_pages"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("policy_documents.id"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False)
    extracted_text = Column(Text, nullable=True)
    extraction_method = Column(String(50), default="pymupdf", nullable=False)
    extraction_quality = Column(
        Enum("normal", "low", "empty", "needs_ocr", name="extraction_quality_enum"),
        default="normal",
        nullable=False,
    )
    extraction_warning = Column(Text, nullable=True)
    char_count = Column(Integer, default=0)

    # Relationships
    document = relationship("PolicyDocument", back_populates="pages")


# ---------------------------------------------------------------------------
# Document Chunks (for ChromaDB embedding)
# ---------------------------------------------------------------------------

class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("policy_documents.id"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    section_heading = Column(String(500), nullable=True)
    chunk_text = Column(Text, nullable=False)
    vector_id = Column(String(100), nullable=True)  # ChromaDB ID

    # Relationships
    document = relationship("PolicyDocument", back_populates="chunks")


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("policy_documents.id"), nullable=False, index=True)
    initiated_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    status = Column(
        Enum("pending", "extracting_requirements", "indexing", "assessing_barriers",
             "generating_recommendations", "validating", "completed", "failed",
             name="analysis_status_enum"),
        default="pending",
        nullable=False,
    )
    stage_details = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    document = relationship("PolicyDocument", back_populates="analyses")
    initiator = relationship("User", foreign_keys=[initiated_by])


# ---------------------------------------------------------------------------
# Policy Requirements
# ---------------------------------------------------------------------------

class PolicyRequirement(Base):
    __tablename__ = "policy_requirements"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("policy_documents.id"), nullable=False, index=True)
    analysis_id = Column(String(36), ForeignKey("analyses.id"), nullable=True)
    title = Column(String(500), nullable=False)
    requirement_text = Column(Text, nullable=False)
    requirement_type = Column(
        Enum("documentation", "eligibility", "procedure", "information", "financial", "other",
             name="requirement_type_enum"),
        default="other",
        nullable=False,
    )
    mandatory_status = Column(
        Enum("mandatory", "optional", "advisory", "unclear", name="mandatory_status_enum"),
        default="unclear",
        nullable=False,
    )
    page_number = Column(Integer, nullable=True)
    section_reference = Column(String(500), nullable=True)
    evidence_quote = Column(Text, nullable=True)
    extraction_status = Column(
        Enum("verified", "needs_review", "uncertain", name="extraction_status_enum"),
        default="needs_review",
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    document = relationship("PolicyDocument", back_populates="requirements")
    findings = relationship("BarrierFinding", back_populates="requirement", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Barrier Findings
# ---------------------------------------------------------------------------

class BarrierFinding(Base):
    __tablename__ = "barrier_findings"

    id = Column(String(36), primary_key=True, default=new_uuid)
    requirement_id = Column(String(36), ForeignKey("policy_requirements.id"), nullable=False, index=True)
    analysis_id = Column(String(36), ForeignKey("analyses.id"), nullable=True)
    category = Column(
        Enum("documentation", "eligibility", "procedural", "information",
             "accessibility", "coordination", "none", name="barrier_category_enum"),
        nullable=False,
    )
    title = Column(String(500), nullable=False)
    explanation = Column(Text, nullable=False)
    affected_groups_json = Column(JSON, nullable=True)
    impact_text = Column(Text, nullable=True)
    policy_objective = Column(Text, nullable=True)
    uncertainties = Column(JSON, nullable=True)
    confidence_score = Column(Float, nullable=True)
    confidence_label = Column(
        Enum("low", "medium", "high", name="confidence_label_enum"),
        default="medium",
        nullable=False,
    )
    confidence_explanation = Column(Text, nullable=True)
    evidence_status = Column(
        Enum("verified", "unverified", "insufficient", name="evidence_status_enum"),
        default="unverified",
        nullable=False,
    )
    review_status = Column(
        Enum("draft", "pending_review", "approved", "rejected", "changes_requested",
             name="review_status_enum"),
        default="draft",
        nullable=False,
    )
    schema_version = Column(String(10), default="1.0", nullable=False)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    requirement = relationship("PolicyRequirement", back_populates="findings")
    creator = relationship("User", back_populates="findings", foreign_keys=[created_by])
    evidence_references = relationship("EvidenceReference", back_populates="finding", cascade="all, delete-orphan")
    recommendation = relationship("Recommendation", back_populates="finding", uselist=False, cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="finding", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Evidence References
# ---------------------------------------------------------------------------

class EvidenceReference(Base):
    __tablename__ = "evidence_references"

    id = Column(String(36), primary_key=True, default=new_uuid)
    finding_id = Column(String(36), ForeignKey("barrier_findings.id"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("policy_documents.id"), nullable=False)
    page_number = Column(Integer, nullable=False)
    quote = Column(Text, nullable=False)
    section_reference = Column(String(500), nullable=True)
    verification_status = Column(
        Enum("verified", "failed", "pending", name="verification_status_enum"),
        default="pending",
        nullable=False,
    )

    # Relationships
    finding = relationship("BarrierFinding", back_populates="evidence_references")


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=new_uuid)
    finding_id = Column(String(36), ForeignKey("barrier_findings.id"), nullable=False, unique=True)
    proposal = Column(Text, nullable=False)
    rationale = Column(Text, nullable=True)
    expected_benefit = Column(Text, nullable=True)
    affected_groups = Column(JSON, nullable=True)
    policy_objective_preserved = Column(Text, nullable=True)
    safeguards_json = Column(JSON, nullable=True)
    risks_json = Column(JSON, nullable=True)
    evidence_limitations = Column(Text, nullable=True)
    status = Column(
        Enum("draft", "pending_review", "approved", "rejected", name="recommendation_status_enum"),
        default="draft",
        nullable=False,
    )

    # Relationships
    finding = relationship("BarrierFinding", back_populates="recommendation")


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

class Review(Base):
    __tablename__ = "reviews"

    id = Column(String(36), primary_key=True, default=new_uuid)
    finding_id = Column(String(36), ForeignKey("barrier_findings.id"), nullable=False, index=True)
    reviewer_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    decision = Column(
        Enum("approve", "reject", "request_changes", name="review_decision_enum"),
        nullable=False,
    )
    comment = Column(Text, nullable=True)
    previous_status = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    finding = relationship("BarrierFinding", back_populates="reviews")
    reviewer = relationship("User", back_populates="reviews")


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class Report(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=new_uuid)
    analysis_id = Column(String(36), ForeignKey("analyses.id"), nullable=False)
    generated_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    report_type = Column(
        Enum("draft", "reviewed", name="report_type_enum"),
        default="draft",
        nullable=False,
    )
    file_storage_key = Column(String(500), nullable=True)
    finding_count = Column(Integer, default=0)
    approved_finding_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    analysis = relationship("Analysis")
    generator = relationship("User", foreign_keys=[generated_by])


# ---------------------------------------------------------------------------
# Audit Logs
# ---------------------------------------------------------------------------

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(100), nullable=True)
    entity_id = Column(String(36), nullable=True)
    metadata_json = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="audit_logs")


# ---------------------------------------------------------------------------
# Citizen Feedback (Public Barrier Reports)
# ---------------------------------------------------------------------------

class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"

    id = Column(String(36), primary_key=True, default=new_uuid)
    document_id = Column(String(36), ForeignKey("policy_documents.id", ondelete="SET NULL"), nullable=True)
    scheme_name = Column(String(300), nullable=False)
    category = Column(String(50), nullable=False, default="other")
    location = Column(String(200), nullable=True)
    description = Column(Text, nullable=False)
    status = Column(
        Enum("new", "reviewed", "addressed", name="feedback_status"),
        default="new",
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    document = relationship("PolicyDocument")
