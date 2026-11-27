"""
PolicyBridge AI — Phase 4 & Phase 5 Tests
Tests chunking, real ChromaDB persistence & document-scoped retrieval,
LLM config guard (no fake AI when unconfigured), Pydantic schema validation,
evidence quote/page verification, and full pipeline orchestration.
"""
import json
from typing import List
import pymupdf
import pytest

from app.core.config import settings
from app.models.models import (
    PolicyDocument, DocumentPage, Analysis,
    PolicyRequirement, BarrierFinding, EvidenceReference, Recommendation,
)
from app.services.chunking_service import chunk_pages
from app.services.embedding_service import index_chunks, retrieve_evidence, EmbeddingProvider
from app.services.llm_service import LLMProvider
from app.services.validation_service import (
    verify_evidence_quote, verify_page_exists,
    validate_barrier_assessment, validate_requirements, validate_recommendation,
)
from app.services.analysis_service import run_full_analysis
from tests.conftest import client, TestingSessionLocal, seed_user, login_user


class DeterministicTestEmbeddingProvider(EmbeddingProvider):
    """Lightweight deterministic character-ngram vector embedder for testing real ChromaDB vector ops."""

    def _vec(self, text: str) -> List[float]:
        # 16-dim normalized bag-of-keywords embedding so semantically related chunks score closest
        keywords = [
            "salary", "income", "slips", "wage", "self-employed",
            "housing", "applicant", "resident", "identity", "biometric",
            "fertilizer", "crop", "farmer", "subsidy", "appeal", "portal",
        ]
        low = text.lower()
        vec = [float(low.count(k) + 0.05) for k in keywords]
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._vec(query)


def _make_housing_pdf() -> bytes:
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text(
        (72, 72),
        "SECTION 1: INCOME VERIFICATION\n"
        "Applicants must submit two consecutive monthly salary slips for income verification.\n\n"
        "SECTION 2: SAFETY COMPLIANCE\n"
        "All construction contractors must submit structural safety certification prior to disbursement."
    )
    b = doc.tobytes()
    doc.close()
    return b


# ---------------------------------------------------------------------------
# Phase 4: Chunking, ChromaDB Persistence & Retrieval Isolation
# ---------------------------------------------------------------------------

class TestPhase4RAGAndValidation:
    def test_chunk_pages_preserves_page_and_heading(self):
        pages = [
            {"page_number": 1, "text": "INCOME VERIFICATION:\n" + ("A" * 950)},
            {"page_number": 2, "text": ""},
            {"page_number": 3, "text": "ELIGIBILITY CRITERIA:\nApplicants must reside in the district."},
        ]
        chunks = chunk_pages(pages)
        assert len(chunks) >= 3
        p1_chunks = [c for c in chunks if c["page_number"] == 1]
        assert len(p1_chunks) == 2
        assert p1_chunks[0]["section_heading"] == "INCOME VERIFICATION:"
        assert all(c["page_number"] != 2 for c in chunks)
        assert any(c["page_number"] == 3 for c in chunks)

    def test_chromadb_persistence_and_document_isolation(self):
        """
        Real ChromaDB PersistentClient test:
        - Indexes Doc A (Housing / salary slips) and Doc B (Agriculture / fertilizer)
        - Retrieval for Doc A NEVER returns Doc B chunks
        - Chunks persist across client calls
        """
        embedder = DeterministicTestEmbeddingProvider()
        doc_a_chunks = chunk_pages([
            {"page_number": 1, "text": "INCOME VERIFICATION:\nApplicants must submit two consecutive monthly salary slips for housing assistance."}
        ])
        doc_b_chunks = chunk_pages([
            {"page_number": 1, "text": "FERTILIZER SUBSIDY:\nFarmers claiming fertilizer subsidy must register crop acreage."}
        ])

        ids_a = index_chunks("doc-a", doc_a_chunks, embedding_provider=embedder)
        ids_b = index_chunks("doc-b", doc_b_chunks, embedding_provider=embedder)
        assert len(ids_a) == 1
        assert len(ids_b) == 1

        # Query about fertilizer while strictly scoped to doc-a must NOT leak doc-b!
        results_a = retrieve_evidence(
            query="fertilizer crop subsidy",
            document_id="doc-a",
            n_results=5,
            embedding_provider=embedder,
        )
        assert len(results_a) == 1
        assert all(r["document_id"] == "doc-a" for r in results_a)
        assert "salary slips" in results_a[0]["text"]
        assert "fertilizer" not in results_a[0]["text"].lower()

        # Query scoped to doc-b returns only doc-b
        results_b = retrieve_evidence(
            query="salary slips",
            document_id="doc-b",
            n_results=5,
            embedding_provider=embedder,
        )
        assert len(results_b) == 1
        assert results_b[0]["document_id"] == "doc-b"
        assert "fertilizer" in results_b[0]["text"].lower()

    def test_missing_api_key_returns_503_never_fakes_results(self):
        seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = login_user("analyst@test.com", "Pass1234!")

        up = client.post(
            "/api/v1/documents",
            data={"title": "Housing Policy", "jurisdiction": "central", "document_type": "scheme_guideline"},
            files={"file": ("housing.pdf", _make_housing_pdf(), "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        old_key = settings.gemini_api_key
        settings.gemini_api_key = ""
        try:
            r = client.post(f"/api/v1/documents/{doc_id}/analysis", headers={"Authorization": f"Bearer {token}"})
            assert r.status_code == 503
            assert "not configured" in r.json()["detail"].lower()
        finally:
            settings.gemini_api_key = old_key

    def test_evidence_quote_and_page_verification(self):
        pages = [
            {"page_number": 1, "text": "Applicants must submit two consecutive monthly salary slips for income verification."},
            {"page_number": 2, "text": "Appeals must be filed within thirty calendar days."},
        ]
        assert verify_page_exists(1, pages) is True
        assert verify_page_exists(99, pages) is False

        assert verify_evidence_quote(
            "Applicants must submit two consecutive   monthly salary slips",
            1,
            pages,
        ) is True
        # Hallucinated quote or wrong page must fail verification
        assert verify_evidence_quote("Aadhaar card is mandatory on page 1", 1, pages) is False
        assert verify_evidence_quote("Applicants must submit two consecutive monthly salary slips", 2, pages) is False
        assert verify_evidence_quote("Applicants must submit two consecutive monthly salary slips", 99, pages) is False

    def test_invalid_ai_output_rejected_by_pydantic(self):
        # Invalid barrier category
        valid, err = validate_barrier_assessment({
            "barrier_identified": True,
            "barrier_category": "invented_category",
            "finding_title": "Test",
            "explanation": "Explanation",
            "confidence": {"score": 0.5, "label": "medium", "explanation": "ok"},
            "evidence_sufficient": True,
        })
        assert valid is None
        assert err is not None

        # Out-of-range confidence score
        valid2, err2 = validate_barrier_assessment({
            "barrier_identified": True,
            "barrier_category": "documentation",
            "finding_title": "Test",
            "explanation": "Explanation",
            "confidence": {"score": 1.4, "label": "high", "explanation": "too high"},
            "evidence_sufficient": True,
        })
        assert valid2 is None
        assert err2 is not None


# ---------------------------------------------------------------------------
# Phase 4 & 5: Full Pipeline Verification (with Deterministic Provider)
# ---------------------------------------------------------------------------

class TestPhase5AnalysisPipeline:
    def test_end_to_end_pipeline_verifies_evidence_and_flags_hallucinations(self):
        user = seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = login_user("analyst@test.com", "Pass1234!")

        # Upload real PDF through API
        up = client.post(
            "/api/v1/documents",
            data={"title": "Urban Housing Assistance Scheme", "jurisdiction": "state", "document_type": "scheme_guideline"},
            files={"file": ("housing.pdf", _make_housing_pdf(), "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        class ScriptedLLM(LLMProvider):
            def generate_text(self, prompt: str, temperature: float = 0.1, max_tokens: int = 4096) -> str:
                if "extract structured requirements" in prompt.lower():
                    return json.dumps({
                        "requirements": [
                            {
                                "requirement_title": "Income verification via salary slips",
                                "requirement_text": "Applicants must submit two consecutive monthly salary slips for income verification.",
                                "requirement_type": "documentation",
                                "mandatory_status": "mandatory",
                                "page_number": 1,
                                "section_reference": "SECTION 1: INCOME VERIFICATION",
                                "evidence_quote": "Applicants must submit two consecutive monthly salary slips for income verification.",
                                "extraction_confidence": "high",
                            },
                            {
                                "requirement_title": "Structural safety certification",
                                "requirement_text": "All construction contractors must submit structural safety certification prior to disbursement.",
                                "requirement_type": "documentation",
                                "mandatory_status": "mandatory",
                                "page_number": 1,
                                "section_reference": "SECTION 2: SAFETY COMPLIANCE",
                                "evidence_quote": "All construction contractors must submit structural safety certification prior to disbursement.",
                                "extraction_confidence": "high",
                            },
                            {
                                "requirement_title": "Fabricated requirement on fake page",
                                "requirement_text": "Must submit non-existent notarized tax clearance.",
                                "requirement_type": "documentation",
                                "mandatory_status": "mandatory",
                                "page_number": 99,
                                "section_reference": "FAKE",
                                "evidence_quote": "Notarized tax clearance from page 99.",
                                "extraction_confidence": "medium",
                            },
                        ],
                        "extraction_summary": "Extracted 3 items",
                        "total_requirements": 3,
                    })
                if "assessing whether a policy requirement" in prompt.lower():
                    if "title: income verification" in prompt.lower():
                        return json.dumps({
                            "schema_version": "1.0",
                            "barrier_identified": True,
                            "barrier_category": "documentation",
                            "finding_title": "Potential income-documentation barrier requiring review",
                            "explanation": "Daily-wage and self-employed workers may lack formal monthly salary slips even with verifiable income.",
                            "policy_objective": "Verify applicant household income to target assistance.",
                            "potentially_affected_groups": [
                                {
                                    "group": "Daily-wage and self-employed applicants",
                                    "reasoning": "Often paid in cash or irregular receipts rather than formal monthly salary slips.",
                                    "basis": "reasoned_inference",
                                }
                            ],
                            "potential_impact": "Eligible informal-sector applicants may struggle to document income.",
                            "confidence": {
                                "score": 0.84,
                                "label": "medium",
                                "explanation": "Source requirement is explicit; real-world impact requires local verification.",
                            },
                            "evidence_sufficient": True,
                            "uncertainties": ["Whether local authorities already accept alternative certificates."],
                            "review_note": "Confirm permitted alternative income proofs under state rules.",
                        })
                    if "title: structural safety" in prompt.lower():
                        return json.dumps({
                            "schema_version": "1.0",
                            "barrier_identified": False,
                            "barrier_category": "none",
                            "finding_title": "No potential barrier identified: Structural safety certification",
                            "explanation": "Legitimate structural safety requirement essential for beneficiary protection.",
                            "policy_objective": "Ensure housing structural safety.",
                            "potentially_affected_groups": [],
                            "potential_impact": "Standard contractor safety safeguard.",
                            "confidence": {
                                "score": 0.90,
                                "label": "high",
                                "explanation": "Essential safety safeguard supported by text.",
                            },
                            "evidence_sufficient": True,
                            "uncertainties": [],
                        })
                    # Hallucinated / insufficient evidence requirement
                    return json.dumps({
                        "schema_version": "1.0",
                        "barrier_identified": True,
                        "barrier_category": "documentation",
                        "finding_title": "Unverified finding from missing page",
                        "explanation": "Cannot verify page 99.",
                        "potentially_affected_groups": [],
                        "confidence": {"score": 0.3, "label": "low", "explanation": "No evidence found."},
                        "evidence_sufficient": False,
                        "uncertainties": ["Page 99 does not exist in source document."],
                    })
                if "generating alternative approaches" in prompt.lower():
                    return json.dumps({
                        "proposal": "Accept bank statements, tax returns, or authorised self-declaration where permitted alongside salary slips.",
                        "rationale": "Reduces exclusion of informal-sector workers while retaining income verification.",
                        "expected_benefit": "Daily-wage and self-employed households can demonstrate income.",
                        "affected_groups": ["Daily-wage workers", "Self-employed applicants"],
                        "policy_objective_preserved": "Income eligibility verification remains enforced.",
                        "verification_safeguards": [
                            "Cross-check bank/UPI statements or official income certificate",
                            "Random post-award audit sampling for self-declarations",
                        ],
                        "risks": ["Alternative proofs may vary in consistency and require reviewer training."],
                        "evidence_limitations": "Requires confirmation of statutory permissibility.",
                        "human_review_required": True,
                        "review_note": "Verify statutory authority for alternative income proofs.",
                    })
                raise AssertionError(f"Unexpected prompt: {prompt[:120]}")

        db = TestingSessionLocal()
        analysis = Analysis(document_id=doc_id, initiated_by=user.id, status="pending")
        db.add(analysis)
        db.commit()
        db.refresh(analysis)
        analysis_id = analysis.id

        run_full_analysis(
            analysis_id=analysis_id,
            db=db,
            llm_provider=ScriptedLLM(),
            embedding_provider=DeterministicTestEmbeddingProvider(),
        )
        db.close()

        # Verify results via real REST endpoints
        status_resp = client.get(f"/api/v1/analyses/{analysis_id}/status", headers={"Authorization": f"Bearer {token}"})
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "completed"

        reqs = client.get(f"/api/v1/analyses/{analysis_id}/requirements", headers={"Authorization": f"Bearer {token}"}).json()
        assert len(reqs) == 3
        salary_req = next(r for r in reqs if "salary slips" in r["requirement_text"])
        assert salary_req["page_number"] == 1
        assert salary_req["extraction_status"] == "verified"

        fake_req = next(r for r in reqs if "Fabricated" in r["title"])
        assert fake_req["page_number"] is None  # Invalid page 99 rejected!
        assert fake_req["extraction_status"] == "uncertain"

        findings_list = client.get(f"/api/v1/findings?document_id={doc_id}", headers={"Authorization": f"Bearer {token}"}).json()
        assert findings_list["total"] == 3

        salary_finding = next(f for f in findings_list["items"] if f["category"] == "documentation" and f["evidence_status"] == "verified")
        assert salary_finding["review_status"] == "draft"
        assert salary_finding["recommendation"] is not None
        assert len(salary_finding["recommendation"]["safeguards_json"]) == 2
        assert len(salary_finding["evidence_references"]) >= 1
        assert salary_finding["evidence_references"][0]["page_number"] == 1

        safety_finding = next(f for f in findings_list["items"] if f["category"] == "none")
        assert safety_finding["recommendation"] is None  # Legitimate safeguard gets no unnecessary barrier proposal

        insufficient_finding = next(f for f in findings_list["items"] if f["evidence_status"] == "insufficient")
        assert insufficient_finding["evidence_status"] == "insufficient"
