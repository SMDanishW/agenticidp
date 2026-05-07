# AgenticIDP — Intelligent Document Processing

A self-healing multi-agent pipeline for extracting structured data from PDFs and scanned images. Each document flows through seven specialized agents (Intake → OCR → Classification → Extraction → Validation → Correction → Audit) with automatic retries, a human review queue, and a real-time Next.js dashboard.

---

## Architecture

```
Upload → [Intake] → [OCR / PyMuPDF] → [Classification] → [Extraction]
                                                                ↓
                                              [Validation] ←→ [Correction]  (up to 3 retries)
                                                                ↓
                                                    [Audit] → completed / human_review
```

**Inference routing**
| Task | Provider | Model |
|---|---|---|
| Vision (scanned docs) | Groq | `meta-llama/llama-4-scout-17b-16e-instruct` |
| Extraction | Groq | same |
| Classification / Reasoning / Validation | Mistral | `mistral-small-latest` |

**Tech stack**
- **Backend**: Python 3.11, FastAPI, SQLAlchemy (async), asyncpg, Alembic
- **Queue**: Celery + Redis
- **Storage**: PostgreSQL (jobs), local filesystem (uploads)
- **Frontend**: Next.js 14 (App Router), Tailwind CSS, WebSockets

---

## Prerequisites

- Docker Desktop (for containerised setup), or:
  - Python 3.11+, Node 20+, PostgreSQL 16, Redis 7
- Groq API key — [console.groq.com](https://console.groq.com)
- Mistral API key — [console.mistral.ai](https://console.mistral.ai)

---

## Quick start (Docker)

```bash
# 1. Copy env and fill in your API keys
cp backend/.env.example backend/.env

# 2. Start all services
docker compose up --build

# 3. Open the dashboard
open http://localhost:3000
```

Services started: `postgres`, `redis`, `minio`, `backend` (FastAPI), `worker` (Celery), `frontend` (Next.js).

---

## Local development (manual)

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # fill GROQ_API_KEY, MISTRAL_API_KEY
```

Apply database migrations (first run):

```bash
alembic upgrade head
# If tables already exist from a previous init_db() call:
alembic stamp head
```

Start the API server:

```bash
uvicorn app.main:app --reload
```

### 2. Celery worker (second terminal)

```bash
cd backend
# Activate venv first
celery -A app.worker.celery_app worker --loglevel=info -P solo
```

> `-P solo` is required on Windows. Use `-P prefork` on Linux/macOS for concurrency.

### 3. Frontend (third terminal)

```bash
cd frontend/nextjs-dashboard
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## Environment variables

Create `backend/.env`:

```env
# Required
GROQ_API_KEY=gsk_...
MISTRAL_API_KEY=...

# Database (defaults work for local Docker setup)
DATABASE_URL=postgresql+asyncpg://agenticidp:agenticidp@localhost/agenticidp

# Redis
REDIS_URL=redis://localhost:6379/0

# Upload directory
UPLOAD_DIR=uploads

# Admin credentials (created on startup if not present)
ADMIN_EMAIL=admin@agenticidp.local
ADMIN_PASSWORD=admin1234

# Optional model overrides
GROQ_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
MISTRAL_MODEL=mistral-small-latest
```

---

## Default login

| Field | Value |
|---|---|
| Email | `admin@agenticidp.local` |
| Password | `admin1234` |

Change the `ADMIN_EMAIL` / `ADMIN_PASSWORD` environment variables before going to production.

---

## Supported file types

PDF (digital and scanned), PNG, JPEG, TIFF, BMP, WEBP.

Scanned PDFs are automatically detected by the OCR agent: pages are rendered to images via PyMuPDF and sent to the vision model.

---

## Agent pipeline

| Agent | Responsibility |
|---|---|
| **Intake** | Validates file, detects MIME type |
| **OCR** | Extracts text (pdfplumber for digital PDFs, Tesseract for images); renders scanned PDFs to images via PyMuPDF |
| **Classification** | Identifies document type (invoice, contract, medical report, …) |
| **Extraction** | Extracts structured fields based on document type schema |
| **Validation** | Rule-based + LLM semantic validation of extracted fields |
| **Correction** | Self-healing: targeted re-extraction → visual model switch → page-context re-extraction |
| **Audit** | Scores overall confidence, assigns final status |

The Extraction → Validation → Correction loop retries up to 3 times before routing to human review.

---

## API reference

All endpoints require `Authorization: Bearer <token>` except where noted.

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/auth/token` | Login, returns JWT |
| `POST` | `/api/v1/auth/register` | Register new user |
| `POST` | `/api/v1/jobs` | Upload document, start pipeline |
| `GET` | `/api/v1/jobs?skip=0&limit=20` | List jobs (paginated) |
| `GET` | `/api/v1/jobs/{id}` | Get job details |
| `DELETE` | `/api/v1/jobs/{id}` | Delete job and file |
| `GET` | `/api/v1/jobs/{id}/file?token=` | Stream original file (token in query) |
| `GET` | `/api/v1/jobs/{id}/export?format=json\|csv` | Download extracted fields |
| `POST` | `/api/v1/jobs/{id}/retry/{agent}` | Re-run pipeline from a specific agent |
| `GET` | `/api/v1/review` | List jobs awaiting human review |
| `POST` | `/api/v1/review/{id}/approve` | Approve and mark completed |
| `POST` | `/api/v1/review/{id}/reject` | Reset and re-queue for processing |
| `GET` | `/api/v1/jobs/{id}/ws?token=` | WebSocket — real-time pipeline events |
| `GET` | `/api/v1/health` | Health check |

Retryable agents: `ocr`, `classification`, `extraction`, `validation`, `correction`, `audit`.

---

## Frontend features

- **Upload**: drag-and-drop or file picker (PDF / image); client + server file type validation
- **Job list**: paginated, auto-polls every 5 s, inline delete
- **Job detail**: split view — extracted fields (left) + source PDF/image (right)
- **Agent trace**: expandable per-agent cards with output, errors, confidence, duration; **Retry** button on every agent (re-runs that agent and all downstream)
- **Validation panel**: highlights field-level errors
- **Export**: download extracted fields as JSON or CSV
- **Human review queue**: approve or reject & reprocess
- **Real-time updates**: WebSocket streams agent events as the pipeline runs

---

## Project structure

```
agenticidp/
├── backend/
│   ├── app/
│   │   ├── agents/          # One file per agent
│   │   ├── api/             # FastAPI routes + WebSocket
│   │   ├── models/          # Pydantic schemas, SQLAlchemy models
│   │   ├── orchestrator/    # DocumentPipeline
│   │   ├── services/        # Inference router, auth, job store, event bus
│   │   └── worker/          # Celery task
│   ├── alembic/             # DB migrations
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/nextjs-dashboard/
│   ├── app/                 # Next.js App Router pages
│   ├── components/          # UI components
│   ├── lib/                 # API client, auth, types, WebSocket
│   └── Dockerfile
├── prompts/                 # Optional external prompt files
├── docker-compose.yml
└── README.md
```
