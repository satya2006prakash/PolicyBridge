# PolicyBridge AI — Evaluation Plan & Test Coverage

## Important Honesty Rule

No fabricated benchmark scores are reported in this document. Automated unit and integration tests verify structural correctness, access control, evidence-validation logic, ChromaDB retrieval isolation, and workflow persistence. End-to-end empirical precision/recall metrics require an expert-annotated gold-standard dataset of 5–10 official policy documents run against a configured `GEMINI_API_KEY`.

---

## Gold-Standard Evaluation Protocol (Spec Section 18)

To measure real-world precision and recall:
1. Curate **5–10 official public policy PDFs** (covering central/state schemes, documentation rules, eligibility criteria, and legitimate strict safeguards).
2. Have domain reviewers independently annotate:
   - **20–30 policy requirements** (with exact page numbers and verbatim quotes)
   - **10–15 potential administrative barriers** across the 6 categories
   - **Negative controls** (legitimate safety, fraud-prevention, or statutory safeguards that must not be flagged as unnecessary barriers)
3. Run the live pipeline and record:
   - Dataset size and annotation protocol
   - Requirement extraction precision & recall
   - Barrier precision & recall
   - Evidence accuracy (share of quotes and page numbers verified against source pages)
   - Reviewer usefulness rating for proposed safeguards
   - End-to-end processing time

---

## Automated Verification Suite (Verified Locally)

The backend `pytest` suite covers all essential system invariants and security test cases:
- **Authentication & RBAC (`tests/test_api.py`)**: Password hashing, JWT authentication, deactivated account rejection, admin-only user & audit endpoints, reviewer upload restriction, cross-user document isolation (Essential Test Case #10), and SQLite persistence across engine restarts.
- **PDF Validation & Extraction (`tests/test_extraction.py`)**: Multi-page text PDF extraction, scanned image-only PDF flagging (`needs_ocr`, Essential Test Case #2), corrupt & encrypted PDF rejection (Essential Test Case #3), mixed blank/text page numbering preservation (Essential Test Case #4), and Phase 2 `OCRProvider` interface verification.
- **RAG, Schema & Evidence Verification (`tests/test_rag_and_analysis.py`)**: Overlapping chunk generation, real `chromadb.PersistentClient` persistence & strict `document_id` filtering (zero cross-document leakage), missing `GEMINI_API_KEY` error handling (`503` with zero fake AI output), Pydantic schema rejection of invalid categories/scores, quote/page citation verification rejecting hallucinated page 99 references, and full pipeline execution with deterministic providers.
- **Review Workflow & Traceable PDF Reports (`tests/test_review_and_reports.py`)**: Draft editing, marking insufficient evidence, editing recommendations, mandatory rejection/changes comments, rejection of approving an already rejected finding (Essential Test Case #11), role enforcement between draft vs reviewed PDF reports (Essential Test Case #12), and ReportLab PDF content verification via PyMuPDF.
