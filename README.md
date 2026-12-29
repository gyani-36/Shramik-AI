# Shramik AI

Monorepo foundation for a multilingual, voice-first worker protection and labour compliance platform.

## Prerequisites

- Node.js 24+ and npm 11+
- Python 3.14+
- Git

## Install

From the repository root:

```powershell
npm --prefix frontend/admin-dashboard install
npm --prefix frontend/worker-dashboard install
py -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

Copy `.env.example` to `.env` and set local values. Never commit `.env`.

## Run

Start each application in a separate terminal:

Admin dashboard:

```powershell
npm --prefix frontend/admin-dashboard run dev
```

Worker dashboard:

```powershell
npm --prefix frontend/worker-dashboard run dev
```

Backend (run from `backend/`):

```powershell
Set-Location backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

## Ports

- Admin dashboard: http://localhost:5173
- Worker dashboard: http://localhost:5174
- FastAPI: http://localhost:8000
- Health check: http://localhost:8000/health

## Admin Dashboard API integration

The Admin Dashboard reads its API settings from `frontend/admin-dashboard/.env.local` (copy it from `frontend/admin-dashboard/.env.example`). Restart Vite after changing environment values.

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_API_MODE=demo
```

`VITE_API_BASE_URL` may be an API origin (`http://localhost:8000`) or include `/api/v1`; the client appends the contract version exactly once.

Supported `VITE_API_MODE` values:

- `demo` (default): keeps the existing synthetic records and localStorage-backed complaint, claim, and policy demo updates.
- `api`: calls the documented `/api/v1` service endpoints and displays request errors instead of substituting demo records.
- `api-with-demo-fallback`: calls those endpoints first, then uses the existing demo/localStorage behavior only when the server is unreachable or returns an unimplemented-route response. A persistent workspace notice identifies fallback use. Authentication, validation, and other domain errors are not masked by demo fallback.

The backend currently implements only `GET /health`; the domain routes in [docs/api-contract.md](./docs/api-contract.md) are proposed, so `api` mode will report errors until the backend implements them. Some overview, project, search, and insight sections remain static demo content and are labeled as such. Protected API calls need an access token supplied by the future authentication integration through the in-memory `setApiAccessToken` service hook. Do not put bearer tokens, `GEMINI_API_KEY`, `SECRET_KEY`, or any other secret in a `VITE_*` setting or frontend source.

Policy PDF uploads are sent to the documented backend upload route in API mode. Demo mode stores only metadata in this browser; fallback mode can also fall back to metadata-only behavior. Confirm backend file storage and indexing state from its response before relying on an uploaded record.

## Voice and AI preparation

The backend includes `google-genai` for Gemini integration. Speech-to-text, text-to-speech, OCR and document processing are intentionally not implemented or bound to platform-sensitive local packages yet. Prefer managed APIs for the initial deployment, then evaluate local packages only when latency, privacy or offline requirements justify their system-level dependencies.

The text-based AI modules are in `backend/app/agents/`: the orchestrator detects language and intent, then routes worker queries to complaint, wage, safety, or text-response agents. Set `GEMINI_API_KEY` in the backend environment to enable Gemini requests. Agent methods return JSON-compatible dictionaries; speech input/output is a separate future phase.

Run the backend tests from `backend/`:

```powershell
.venv/Scripts/python.exe -m pytest
```
