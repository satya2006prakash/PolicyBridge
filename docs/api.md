# PolicyBridge AI — API Reference (`/api/v1`)

All endpoints (except `POST /api/v1/auth/login` and `GET /health`) require a valid Bearer JWT in the `Authorization` header.

## System
- `GET /health` — Service health, environment, and LLM configuration boolean (`llm_configured`). Never exposes secrets.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/login` — Body: `{ "email", "password" }`. Rate-limited. Returns `{ "access_token", "token_type", "user_id", "role", "name" }`.
- `POST /api/v1/auth/logout` — Logs logout audit event.
- `GET /api/v1/auth/me` — Returns authenticated user profile.
- `POST /api/v1/auth/change-password` — Body: `{ "current_password", "new_password" }`.

## User Management — Admin Only (`/api/v1/users`)
- `GET /api/v1/users?skip=0&limit=50` — List users.
- `POST /api/v1/users` — Body: `{ "name", "email", "password", "role" }` (`admin | analyst | reviewer`).
- `PATCH /api/v1/users/{user_id}` — Update `name` or `role`.
- `PATCH /api/v1/users/{user_id}/status` — Body: `{ "is_active": boolean }`.

## Dashboard (`/api/v1/dashboard`)
- `GET /api/v1/dashboard/stats` — Database-derived metrics scoped to the caller's role and authorised documents.

## Documents (`/api/v1/documents`)
- `POST /api/v1/documents` — Multipart form upload (`file`, `title`, `department`, `jurisdiction`, `state_region`, `domain`, `document_type`, `publication_date`, `effective_date`, `source_url`). Validates PDF signature, readability, size, and duplicate hash; runs PyMuPDF extraction. Roles: `admin`, `analyst`.
- `GET /api/v1/documents` — Filtered document library (`search`, `domain`, `jurisdiction`, `status`). Analysts see only their uploads; Reviewers see documents with reviewable findings.
- `GET /api/v1/documents/{document_id}` — Metadata detail (access-checked).
- `GET /api/v1/documents/{document_id}/pages` — Page-by-page extracted text, quality (`normal | low | empty | needs_ocr`), and warnings.
- `GET /api/v1/documents/{document_id}/download` — Streams original PDF from private storage.
- `POST /api/v1/documents/{document_id}/extract` — Re-runs PyMuPDF extraction.
- `DELETE /api/v1/documents/{document_id}` — Deletes DB rows, private file, and ChromaDB chunks (`admin` only).

## Analysis (`/api/v1`)
- `POST /api/v1/documents/{document_id}/analysis` — Starts asynchronous RAG + barrier analysis job (`202 Accepted`). Rate-limited. Returns `503` if `GEMINI_API_KEY` is unconfigured. Roles: `admin`, `analyst`.
- `GET /api/v1/analyses/{analysis_id}` — Analysis metadata & status.
- `GET /api/v1/analyses/{analysis_id}/status` — Current pipeline stage (`pending`, `indexing`, `extracting_requirements`, `assessing_barriers`, `generating_recommendations`, `validating`, `completed`, `failed`).
- `GET /api/v1/analyses/{analysis_id}/requirements` — Structured policy requirements.
- `GET /api/v1/analyses/{analysis_id}/findings` — Summary of findings for this analysis.

## Findings (`/api/v1/findings`)
- `GET /api/v1/findings` — Paginated list with filters (`category`, `confidence`, `review_status`, `document_id`).
- `GET /api/v1/findings/{finding_id}` — Full finding with requirement, retrieved evidence passages, and recommendation.
- `PATCH /api/v1/findings/{finding_id}` — Edit draft (`draft` or `changes_requested` only). Roles: `admin`, `analyst`.
- `PATCH /api/v1/findings/{finding_id}/recommendation` — Edit recommendation proposal/safeguards/risks (`admin`, `analyst` on drafts, `reviewer` while pending review).
- `POST /api/v1/findings/{finding_id}/mark-insufficient` — Mark finding as `insufficient` evidence with audit entry.
- `POST /api/v1/findings/{finding_id}/submit-review` — Moves finding to `pending_review`.
- `POST /api/v1/findings/{finding_id}/regenerate` — Logs regeneration request.
- `GET /api/v1/findings/{finding_id}/evidence` — Evidence passages for the finding.

## Reviews (`/api/v1`)
- `GET /api/v1/reviews/queue` — Pending review findings (`admin`, `reviewer`).
- `POST /api/v1/findings/{finding_id}/review` — Body: `{ "decision": "approve|reject|request_changes", "comment": "..." }`. Comment mandatory for `reject` and `request_changes`. Cannot re-approve already rejected findings.
- `GET /api/v1/findings/{finding_id}/review-history` — Chronological review log.

## Reports (`/api/v1`)
- `POST /api/v1/analyses/{analysis_id}/reports?report_mode=draft|reviewed` — Generates PDF report via ReportLab. Analysts may generate `draft` (`Unreviewed AI Analysis`) only; `admin` and `reviewer` may generate `reviewed` reports containing solely approved findings.
- `GET /api/v1/reports` — List generated reports.
- `GET /api/v1/reports/{report_id}` — Report metadata.
- `GET /api/v1/reports/{report_id}/download` — Download generated PDF.

## Audit Logs (`/api/v1/audit-logs`)
- `GET /api/v1/audit-logs` — Non-sensitive activity log (`admin` only).
