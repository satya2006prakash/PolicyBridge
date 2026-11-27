# PolicyBridge AI

**Evidence-based policy intelligence for more accessible public services.**

PolicyBridge AI is a policy-analysis and decision-support platform for authorised analysts, researchers, and reviewers. It helps identify potential administrative barriers in government policy documents, provides evidence-linked findings, and supports a structured human review workflow.

> ⚠️ AI-generated analysis is preliminary and requires expert review. This platform does not provide legal advice, automatically amend policies, or represent any government-approved position.

---

## Features

- **Secure login** with role-based access (Admin / Analyst / Reviewer)
- **Document library** — upload and manage official policy PDFs privately
- **PDF extraction** — page-level text extraction with PyMuPDF, extraction quality reporting
- **AI requirement extraction** — structured extraction of eligibility conditions, documentation requirements, and procedures
- **Barrier analysis** — 6-category administrative barrier framework with evidence retrieval (RAG)
- **Alternative recommendations** — AI-generated proposals with safeguards and trade-off analysis
- **Human review workflow** — approve / reject / request changes with mandatory comments
- **Policy comparison** — side-by-side view of existing requirement vs. proposed alternative
- **Traceable reports** — downloadable PDF analysis reports with source page references
- **Full audit trail** — every significant action logged

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript + Vite + Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI + Pydantic |
| Database | SQLite (dev) / PostgreSQL (prod) via SQLAlchemy + Alembic |
| PDF extraction | PyMuPDF |
| Vector database | ChromaDB |
| LLM / Embeddings | Google Gemini API (configurable) |
| Auth | JWT (python-jose) + bcrypt |
| Reports | ReportLab |

---

## Setup

### Prerequisites

- Node.js ≥ 18
- Python ≥ 3.11
- Git

### 1. Clone the repository

```bash
git clone <repo-url>
cd policy-bridge
```

### 2. Backend setup

```bash
cd backend
cp .env.example .env
# Edit .env — add your GEMINI_API_KEY and SECRET_KEY
pip install -r requirements.txt
alembic upgrade head
```

### 3. Frontend setup

```bash
cd frontend
cp .env.example .env.local
npm install
```

### 4. Run (development)

```bash
# Terminal 1 — Backend
cd backend
python -m uvicorn app.main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

Frontend: http://localhost:5173  
Backend API: http://localhost:8000  
API Docs: http://localhost:8000/docs

### 5. First login

The backend seeds a default Admin user on first run. See `backend/.env.example` for the seed credentials. Change the password immediately after first login.

---

## Environment Variables

See `backend/.env.example` and `frontend/.env.example` for all required variables.

**Never commit `.env` files or API keys to source control.**

---

## Project Structure

```
policy-bridge/
├── frontend/          React + TypeScript application
├── backend/           FastAPI application
├── storage/           Private uploaded document storage (gitignored)
├── docs/              Architecture, API, and methodology documentation
└── README.md
```

---

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [AI Methodology](docs/ai-methodology.md)
- [Evaluation](docs/evaluation.md)

---

## Disclaimer

PolicyBridge AI is a research and analysis tool. AI findings are preliminary and require expert human review before any policy action. The platform does not provide legal advice, make binding government decisions, or automatically amend policies. All findings must be clearly labelled as AI-generated drafts until reviewed and approved by qualified reviewers.
