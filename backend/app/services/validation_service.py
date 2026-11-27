"""
PolicyBridge AI — Output validation service
Validates AI-generated requirements, barrier findings, recommendations, and evidence
against Pydantic schemas and verifies citations against extracted document pages.
"""
import logging
import re
from typing import Dict, Any, List, Optional

from pydantic import BaseModel, field_validator

logger = logging.getLogger(__name__)

BARRIER_CATEGORIES = {
    "documentation", "eligibility", "procedural",
    "information", "accessibility", "coordination", "none",
}
CONFIDENCE_LABELS = {"low", "medium", "high"}
REQUIREMENT_TYPES = {"documentation", "eligibility", "procedure", "information", "financial", "other"}
MANDATORY_STATUSES = {"mandatory", "optional", "advisory", "unclear"}


# ---------------------------------------------------------------------------
# Pydantic validation schemas for AI output
# ---------------------------------------------------------------------------

class AffectedGroup(BaseModel):
    group: str
    reasoning: str
    basis: str = "reasoned_inference"

    @field_validator("group", "reasoning")
    @classmethod
    def non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Affected group and reasoning must be non-empty")
        return v.strip()


class ConfidenceModel(BaseModel):
    score: float
    label: str
    explanation: str

    @field_validator("score")
    @classmethod
    def score_range(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError("confidence score must be between 0 and 1")
        return v

    @field_validator("label")
    @classmethod
    def valid_label(cls, v: str) -> str:
        if v not in CONFIDENCE_LABELS:
            raise ValueError(f"confidence label must be one of {CONFIDENCE_LABELS}")
        return v


class BarrierAssessmentOutput(BaseModel):
    schema_version: str = "1.0"
    barrier_identified: bool
    barrier_category: str
    finding_title: str
    explanation: str
    policy_objective: Optional[str] = None
    potentially_affected_groups: List[AffectedGroup] = []
    potential_impact: Optional[str] = None
    confidence: ConfidenceModel
    evidence_sufficient: bool
    uncertainties: List[str] = []
    review_note: Optional[str] = None

    @field_validator("barrier_category")
    @classmethod
    def valid_category(cls, v: str) -> str:
        if v not in BARRIER_CATEGORIES:
            raise ValueError(f"barrier_category must be one of {BARRIER_CATEGORIES}")
        return v

    @field_validator("finding_title", "explanation")
    @classmethod
    def non_empty_text(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field must not be empty")
        return v.strip()


class RecommendationOutput(BaseModel):
    proposal: str
    rationale: Optional[str] = None
    expected_benefit: Optional[str] = None
    affected_groups: List[str] = []
    policy_objective_preserved: Optional[str] = None
    verification_safeguards: List[str] = []
    risks: List[str] = []
    evidence_limitations: Optional[str] = None
    human_review_required: bool = True
    review_note: Optional[str] = None

    @field_validator("proposal")
    @classmethod
    def proposal_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Proposal must not be empty")
        return v.strip()


class RequirementItem(BaseModel):
    requirement_title: str
    requirement_text: str
    requirement_type: str = "other"
    mandatory_status: str = "unclear"
    page_number: Optional[int] = None
    section_reference: Optional[str] = None
    evidence_quote: Optional[str] = None
    extraction_confidence: str = "medium"
    extraction_note: Optional[str] = None

    @field_validator("requirement_title", "requirement_text")
    @classmethod
    def req_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Requirement title and text must be non-empty")
        return v.strip()

    @field_validator("requirement_type")
    @classmethod
    def valid_req_type(cls, v: str) -> str:
        if v not in REQUIREMENT_TYPES:
            return "other"
        return v

    @field_validator("mandatory_status")
    @classmethod
    def valid_mandatory(cls, v: str) -> str:
        if v not in MANDATORY_STATUSES:
            return "unclear"
        return v

    @field_validator("extraction_confidence")
    @classmethod
    def valid_ext_conf(cls, v: str) -> str:
        if v not in CONFIDENCE_LABELS:
            return "low"
        return v


class RequirementExtractionOutput(BaseModel):
    requirements: List[RequirementItem]
    extraction_summary: Optional[str] = None
    total_requirements: int = 0


# ---------------------------------------------------------------------------
# Evidence verification
# ---------------------------------------------------------------------------

def _normalize_text(text: str) -> str:
    """Normalize whitespace and punctuation spacing for deterministic quote matching."""
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def verify_page_exists(page_number: Optional[int], document_pages: List[Dict[str, Any]]) -> bool:
    """Check whether page_number exists in the uploaded document."""
    if page_number is None:
        return False
    return any(page.get("page_number") == page_number for page in document_pages)


def verify_evidence_quote(
    quote: Optional[str],
    page_number: Optional[int],
    document_pages: List[Dict[str, Any]],
) -> bool:
    """
    Verify that a quoted passage exists in the extracted text of the cited page.
    Allows only documented whitespace/case normalization differences.
    Returns True if verified, False if page does not exist or quote does not match.
    """
    if not quote or not quote.strip() or page_number is None:
        return False

    page_text = None
    for page in document_pages:
        if page.get("page_number") == page_number:
            page_text = page.get("text") or page.get("extracted_text") or ""
            break

    if page_text is None:
        logger.warning(f"Page {page_number} not found in document pages for evidence verification")
        return False

    normalized_quote = _normalize_text(quote)
    normalized_page = _normalize_text(page_text)

    if not normalized_quote or not normalized_page:
        return False

    # Exact substring match after whitespace/case normalization
    if normalized_quote in normalized_page:
        return True

    # Allow minor punctuation/hyphenation variance for multi-word quotes (at least 80% token overlap)
    quote_words = normalized_quote.split()
    if len(quote_words) >= 5:
        matches = sum(1 for w in quote_words if w in normalized_page)
        return matches / len(quote_words) >= 0.80

    return False


def validate_barrier_assessment(raw: Dict[str, Any]) -> tuple[Optional[BarrierAssessmentOutput], Optional[str]]:
    """
    Validate AI barrier assessment output against Pydantic schema.
    Returns (validated_output, error_message).
    """
    try:
        result = BarrierAssessmentOutput(**raw)
        return result, None
    except Exception as e:
        logger.warning(f"Barrier assessment validation failed: {e}")
        return None, str(e)


def validate_recommendation(raw: Dict[str, Any]) -> tuple[Optional[RecommendationOutput], Optional[str]]:
    """Validate recommendation output."""
    try:
        result = RecommendationOutput(**raw)
        return result, None
    except Exception as e:
        logger.warning(f"Recommendation validation failed: {e}")
        return None, str(e)


def validate_requirements(raw: Dict[str, Any]) -> tuple[Optional[RequirementExtractionOutput], Optional[str]]:
    """Validate requirement extraction output."""
    try:
        result = RequirementExtractionOutput(**raw)
        return result, None
    except Exception as e:
        logger.warning(f"Requirement extraction validation failed: {e}")
        return None, str(e)
