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

## Voice and AI preparation

The backend includes `google-genai` for Gemini integration. Speech-to-text, text-to-speech, OCR and document processing are intentionally not implemented or bound to platform-sensitive local packages yet. Prefer managed APIs for the initial deployment, then evaluate local packages only when latency, privacy or offline requirements justify their system-level dependencies.
