# Shramik AI Backend

FastAPI and SQLAlchemy backend for Shramik AI. Implemented resource routes are
listed below and in the shared
[`../docs/api-contract.md`](../docs/api-contract.md). Other domain routes remain
proposed and are not implemented.

## Requirements

- Python 3.14 (or a Python version compatible with the pinned requirements)
- PowerShell on Windows

## Setup

From the repository root:

```powershell
if (-not (Test-Path backend/.venv)) {
    py -3.14 -m venv backend/.venv
}
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

Edit `backend/.env` for local settings. The default database is SQLite at
`backend/shramik_ai.db` when the server is started from the `backend/` folder.
Generate a local signing key before using the token utilities:

```powershell
backend/.venv/Scripts/python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Put the generated value in `SECRET_KEY` in `backend/.env`. Do not commit
`backend/.env`; never put backend secrets in either frontend's `VITE_*`
environment variables.

## Run

From the repository root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The server allows local dashboard origins `http://localhost:5173` and
`http://localhost:5174`. Interactive OpenAPI documentation is available at
`http://localhost:8000/docs`; ReDoc is at `http://localhost:8000/redoc`.

## Implemented resource routes

All resource endpoints use the `/api/v1` prefix and the contract's `data` /
`meta` success envelope and paginated list metadata.

- Workers: `POST /workers`, `GET /workers`, `GET /workers/{workerId}`
- Attendance: `POST /attendance`, `GET /attendance`
- Wages: `POST /wages`, `GET /wages`, `GET /workers/{workerId}/wages`
- Complaints: `POST /complaints`, `GET /complaints`,
  `GET /complaints/{complaintId}`, and
  `PATCH /complaints/{complaintId}/status`

The database contains worker, attendance, wage, complaint, and append-only
complaint status history tables. SQLite foreign-key checks, unique worker phone
numbers, unique worker/date attendance, status checks, and integer-paise wage
constraints are enabled.

## Health and database

`GET http://localhost:8000/health` keeps the contract's compatible success
body, `{"status":"ok"}`, and only returns it after a SQL `SELECT 1` succeeds.
Database connectivity failures return HTTP 503 without exposing connection
details. The application initializes registered SQLAlchemy metadata at startup.
The default SQLite file is created under the current working directory, so run
Uvicorn from `backend/` for the documented `backend/shramik_ai.db` location.

Run the backend tests from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Authorization and remaining authentication work

Resource endpoints require a signed bearer token with a trusted `sub` and
`role` claim. Worker-owned profile, attendance, wage, and complaint reads are
restricted to the token subject; supervisor routes require scoped
`projectIds`; worker and wage administration requires the `admin` role.
Attendance creation permits `admin` or an assigned `site_supervisor`, while
complaint status updates are currently admin-only. Tokens cannot be
issued through this API: worker OTP, admin OIDC, identity provisioning,
refresh/revocation, issuer/audience checks, grievance-reviewer provisioning,
and tenant scoping remain unimplemented. The local HS256/Argon2 utilities do
not authenticate a person or provide a production sign-in flow. Configure a
non-empty `SECRET_KEY` and integrate a trusted issuer before deployment.

`POST /api/v1/complaints` requires an `Idempotency-Key`; an identical retry
returns the original complaint. Complaint evidence uploads are not implemented;
only an empty `evidenceFiles` array is accepted. Complaint assessments remain
null and no legal/insurance eligibility is inferred. Project records, project
assignment management, and database migrations are also outside this milestone;
`create_all` creates missing tables but does not migrate changed schemas.
