# PolicyBridge AI — System Architecture

## Component Architecture

```
Authorised User
    │
    ▼
React Frontend (Vite + TypeScript)
    │  REST API calls (axios, /api/v1/*)
    ▼
FastAPI Backend
    ├── Authentication & RBAC (JWT, role checks)
    ├── Document Service
    │   ├── Private File Storage (local dev / object storage in prod)
    │   └── PyMuPDF Text Extraction → Page-level text in DB
    ├── Analysis Service
    │   ├── Chunking & Embedding → ChromaDB Vector Store
    │   ├── LLM Requirement Extraction (Gemini)
    │   ├── Barrier Assessment (6-category framework)
    │   ├── Evidence Retrieval (ChromaDB, filtered by document ID)
    │   ├── Recommendation Generation
    │   └── Schema & Evidence Validation (Pydantic)
    ├── Review Service (approve / reject / request changes)
    ├── Report Service (ReportLab PDF export)
    └── Audit Log Service
         │
         ▼
    SQLite (dev) / PostgreSQL (prod) — source of truth
    ChromaDB — vector retrieval only
```

## Architecture Principles

1. The frontend never calls the LLM provider directly.
2. All privileged operations pass through the FastAPI backend.
3. The relational database is the authoritative store for users, documents, findings, reviews, and reports.
4. ChromaDB is used only for vector retrieval; original text is stored in the relational DB.
5. Original PDF files are stored privately — not via public URLs.
6. All AI output passes Pydantic schema validation and evidence verification before being treated as a finding.
7. LLM integration is behind a service interface so the provider can be swapped without redesigning the application.
8. ChromaDB retrieval is always filtered by document ID to prevent evidence from one document mixing into another.

## Data Flow — New Analysis

1. User uploads PDF → validated (type, MIME, size, signature).
2. PDF stored privately with internal file key.
3. PyMuPDF extracts text page by page → stored in `document_pages` table.
4. Text chunked and embedded → stored in ChromaDB with doc_id metadata.
5. LLM extracts structured requirements from page text.
6. For each requirement, ChromaDB retrieval fetches supporting chunks from the same document.
7. LLM performs barrier assessment against 6-category framework.
8. LLM generates alternative recommendations with safeguards.
9. All output validated against Pydantic schemas + evidence verification.
10. Findings stored in DB with `draft` / `unverified` status.
11. Analyst reviews and submits for expert review.
12. Reviewer approves / rejects / requests changes.
13. Report generated from approved findings with source page references.

## Security Model

- Passwords hashed with bcrypt.
- JWT tokens with configurable expiry.
- Role-based access enforced in every backend endpoint (not just UI).
- Uploaded documents accessible only to authorised users.
- ChromaDB retrieval filtered by authorised document IDs.
- LLM system prompt treats document content as untrusted data only.
- Secrets in environment variables only; never in code or committed files.
- CORS restricted to configured origins.
- Rate limiting on auth and expensive AI endpoints.
- Audit log for all significant actions.
