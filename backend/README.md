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

Protected resource endpoints require a signed bearer token. Worker profile,
attendance, wage, and complaint access is restricted to the token's worker ID;
supervisor routes require scoped `projectIds`; administrative actions require
the `admin` role. Attendance creation permits `admin` or an assigned
`site_supervisor`, while complaint status updates are currently admin-only.

### Development-only demo sign-in

The API provides `POST /api/v1/auth/token` and `GET /api/v1/me` for local
integration testing. Demo sign-in is disabled by default and is accepted only
when `APP_ENV=development` and `DEMO_AUTH_ENABLED=true`. Startup validation
rejects enabling it in staging or production. It supports one environment-
configured demo admin and one existing worker record; it is not worker OTP,
admin OIDC, or production identity provisioning.

1. Keep `DEMO_AUTH_ENABLED=false` until local setup is ready.
2. Generate an Argon2 hash interactively from the `backend/` directory; the
   password is prompted securely and is not passed as a command-line argument:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.hash_demo_password
   ```

3. Configure `APP_ENV=development`, `DEMO_AUTH_ENABLED=true`, distinct
   `DEMO_ADMIN_USERNAME` and `DEMO_WORKER_USERNAME`, their generated
   `DEMO_ADMIN_PASSWORD_HASH` and `DEMO_WORKER_PASSWORD_HASH`, and an existing
   `DEMO_WORKER_ID` in the local `backend/.env`. Configure a non-empty
   `SECRET_KEY` as described above. Never store demo plaintext passwords in
   `.env` or commit `.env`; treat password hashes as sensitive configuration.
4. Sign in with JSON `username` and `password` at `POST /api/v1/auth/token`.
   The standard response envelope returns `accessToken`, `tokenType`,
   `expiresIn` (seconds), and minimal user identity. Send the token as
   `Authorization: Bearer <accessToken>`. `GET /api/v1/me` returns the
   authenticated identity; worker identity is tied to the configured existing
   worker ID. The client cannot choose a role or worker ID.

JWTs use HS256 with the configured issuer and audience and required `sub`,
`iat`, and `exp` claims. Tokens are short-lived access tokens. Refresh,
revocation, rate limiting, account management, trusted worker OTP, admin OIDC,
tenant provisioning, and production sign-in remain unimplemented. Keep demo
auth disabled outside local development and connect a trusted identity
provider before deployment. No credentials, password hashes, or tokens are
logged.

`POST /api/v1/complaints` requires an `Idempotency-Key`; an identical retry
returns the original complaint. Complaint evidence uploads are not implemented;
only an empty `evidenceFiles` array is accepted. Complaint assessments remain
null and no legal/insurance eligibility is inferred. Project records, project
assignment management, and database migrations are also outside this milestone;
`create_all` creates missing tables but does not migrate changed schemas.
