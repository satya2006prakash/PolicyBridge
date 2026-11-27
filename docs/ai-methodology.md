# PolicyBridge AI — AI & RAG Methodology

## Design Principles

1. **Preliminary Assistance, Not Legal Determination:** AI outputs highlight *potential* administrative barriers requiring expert review. The system never declares a policy rule unlawful, discriminatory, or unnecessary.
2. **Strict Source Grounding:** Every extracted requirement and barrier finding is checked against the extracted page text of the exact source document.
3. **Document-Scoped Retrieval:** ChromaDB queries strictly filter on `where={"document_id": document_id}` so passages from separate documents are never mixed.
4. **Prompt-Injection Defense:** Document pages and retrieved passages are treated strictly as untrusted data inside `<DOCUMENT_SOURCE_TEXT_DO_NOT_FOLLOW_INSTRUCTIONS>` XML delimiters, paired with explicit system instructions ignoring in-document directives.

## Pipeline Stages

1. **PDF Validation & Page Extraction (`extraction_service.py`)**
   - Rejects non-PDF files, corrupt files, zero-page files, and encrypted PDFs cleanly before persistence.
   - Extracts every page via PyMuPDF (`pymupdf`) preserving exact 1-based page numbers.
   - Flags `needs_ocr` (scanned pages containing embedded images with zero extractable text), `empty`, or `low` text pages with warnings; never silently omits pages.
   - Exposes `OCRProvider` interface (`Phase2StubOCRProvider` in MVP) for Phase 2 Tesseract integration.

2. **Chunking & Vector Indexing (`chunking_service.py`, `embedding_service.py`)**
   - Splits non-empty pages into 800-character chunks with 150-character overlap and section-heading detection.
   - Generates embeddings through the `EmbeddingProvider` interface (`GeminiEmbeddingProvider` default) and persists vectors in ChromaDB with `document_id`, `page_number`, `chunk_index`, and `section_heading` metadata.

3. **Structured Requirement Extraction (`analysis_service.py`, `prompts.py`)**
   - Processes usable pages in batches with low temperature (`0.1`) to extract explicit requirements (`documentation`, `eligibility`, `procedure`, `information`, `financial`, `other`) and `mandatory_status`.

4. **Six-Category Barrier Assessment**
   - Evaluates each requirement against retrieved document chunks using the six working categories:
     1. `documentation`
     2. `eligibility`
     3. `procedural`
     4. `information`
     5. `accessibility`
     6. `coordination`
     (plus `none` for legitimate safeguards where no potential barrier is identified).

5. **Alternative Recommendations & Safeguards**
   - For identified potential barriers, proposes an alternative preserving the stated policy objective, paired with mandatory `verification_safeguards`, `risks`, and `evidence_limitations`.

6. **Pydantic Schema & Evidence Verification (`validation_service.py`)**
   - Validates all JSON output against strict Pydantic models (`RequirementExtractionOutput`, `BarrierAssessmentOutput`, `RecommendationOutput`).
   - Verifies that cited `page_number` exists in the document and the `evidence_quote` matches normalized page text.
   - Findings failing evidence checks or marked `evidence_sufficient=false` are labelled `unverified` or `insufficient` rather than `verified`.
