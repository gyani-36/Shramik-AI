# Shramik AI Shared API Contract

**Status:** Integration proposal for the four project workstreams. This document is a contract proposal, not evidence that the proposed endpoints or persistence already exist.

## 1. Current implementation and scope

Repository inspection before implementation on 2026-12-29 found:

- The Admin Dashboard is a React/Vite application. Its API base is `VITE_API_BASE_URL` (defaults to `http://localhost:8000`), but several screens currently use local demo data and browser storage.
- The Worker Dashboard is present but is still the Vite starter screen; it has no worker API integration yet.
- FastAPI preserves `GET /health`, returning `{"status":"ok"}`. The backend now implements the worker, attendance, wage, and complaint endpoints marked **Implemented** in §6, backed by SQLAlchemy/SQLite. Other domain routes remain proposed.
- `backend/app/config.py` has SQLite as the configured initial database and CORS origins for the two local dashboard ports.
- The root README documents local ports: Admin `5173`, Worker `5174`, API `8000`.
- The Worker Dashboard remains a Vite starter and is not integrated with these endpoints.

The endpoint inventory below marks the existing health route and the implemented resource routes separately. Rows marked **Proposed** must be implemented and tested by the Backend + Database workstream before a frontend or agent treats them as live.

## 2. Workstream ownership

| Workstream | Owns | Integration responsibilities |
|---|---|---|
| Admin Dashboard | Admin UI, dashboard view models, filters, admin workflows | Call only implemented API endpoints through a service layer; map API fields/statuses to current UI structures; do not treat demo/localStorage changes as server persistence. |
| Worker Dashboard | Worker-facing registration, profile, attendance, wage, complaint and injury experiences | Implement the current starter screen as needed; use the same API base/version, auth, field and language rules; expose only the signed-in worker's records. |
| Agentic AI + Voice Assistant | Conversation orchestration, language detection/response, transcription/TTS integration, preliminary suggestions | Call backend-mediated AI routes; never access the database directly or expose Gemini/service credentials to a browser; return citations/evidence and uncertainty; never approve claims or determine legal eligibility. |
| Backend + Database | FastAPI routes, authentication/authorization, validation, persistence, audit trail, file storage, API-to-agent mediation | Own canonical records and access checks; implement proposed routes, schemas, migrations and errors; document deployment base URL and supported capabilities. |

### Integration rule

The API is the shared boundary. Dashboards must not connect directly to SQLite, Gemini, insurer systems, or government databases. The agent must not bypass backend authorization. A frontend demo action remains a demo action until an implemented endpoint returns a persisted result.

## 3. Base URL, versioning and wire conventions

### Base URL

- Local API origin: `http://localhost:8000`
- Common API base: `http://localhost:8000/api/v1`
- Existing health check (outside the versioned API): `GET http://localhost:8000/health`
- Both dashboards should read `VITE_API_BASE_URL` from their build environment and append `/api/v1` for API calls, unless the configured base already includes that prefix. Do not hardcode a production host.
- Local dashboard origins currently allowed by backend configuration: `http://localhost:5173` and `http://localhost:5174`.

### Versioning

- New routes use `/api/v1`.
- Additive optional fields and new endpoints may be added within v1.
- A breaking rename, incompatible type/enum change, or incompatible behavior requires a new major path such as `/api/v2`; do not silently repurpose v1 fields.
- Keep `/health` compatible with its current response unless a separately coordinated operational change is made.

### Requests

- JSON request bodies use `Content-Type: application/json; charset=utf-8` and UTF-8.
- Use `Authorization: Bearer <access-token>` for authenticated routes.
- Send a unique `X-Request-Id` when available. The backend returns it in response metadata and logs it without logging sensitive body content.
- Use `Idempotency-Key` for retriable creates (complaints, injury reports, claim submissions, voice jobs) so network retries do not duplicate records.
- `POST /api/v1/complaints` requires an `Idempotency-Key` of 1–128 ASCII letters, digits, `.`, `_`, `:`, or `-`; reusing it with the same worker and same payload returns the original complaint, while a different payload returns `409 IDEMPOTENCY_CONFLICT`.
- Use `If-Match` with a resource ETag or an explicit `expectedUpdatedAt` on concurrent status changes. The implementation team must choose one consistently before shipping concurrency-sensitive updates.
- Query filters are URL encoded. Dates are ISO `YYYY-MM-DD`; timestamps are RFC 3339/ISO 8601 with timezone, normalized to UTC in storage and responses.
- Use `Accept-Language` only as a presentation fallback. The worker's explicit saved `language` preference and per-request AI `language` take precedence.

### Responses and pagination

New v1 success responses use:

```json
{
  "data": {},
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

List responses use `data: []` and pagination metadata:

```json
{
  "data": [],
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z",
    "page": 1,
    "pageSize": 25,
    "total": 0,
    "hasMore": false
  }
}
```

Default list page size is 25; maximum is 100. Use `page` (1-based) and `pageSize`. The existing `/health` response is the documented compatibility exception and remains `{"status":"ok"}`.
Resource-specific metadata may be added when documented. Wage list responses include `meta.totals` with `grossAmountPaise`, `netAmountPaise`, `amountPaidPaise`, `amountPendingPaise`, and `currency: "INR"` computed across all matching records, not just the current page.

API property names are `camelCase`, matching the current JavaScript data/view models. Python implementation may use `snake_case` internally and serialize to this contract.

## 4. Authentication, roles and privacy

### Current implementation and production authentication

- Worker sign-in: phone-based one-time code flow through the proposed worker OTP routes below. Verify OTP server-side; never accept a worker ID or phone number alone as proof of identity.
- If an OTP-verified phone has no linked worker profile, issue only a short-lived registration-scoped token with permission to create/read its registration state; do not grant access to worker records until the profile is approved/activated.
- Admin sign-in: use the deployment's approved identity provider (OIDC/SSO preferred). The provider issues/validates the access token; do not create an insecure hardcoded admin password flow.
- Tokens are short-lived bearer access tokens. Refresh/revocation policy and OTP provider are unresolved deployment choices; see §14.
- Production worker OTP and admin OIDC remain proposed. For local integration testing only, the backend implements a demo username/password flow guarded by `APP_ENV=development` and `DEMO_AUTH_ENABLED=true`; the flag defaults to false and configuration rejects enabling it in staging/production. It authenticates only the configured demo admin or one configured, existing worker. It is not a substitute for OTP, OIDC, account provisioning, or production authentication.
- Demo passwords are verified against Argon2 hashes configured server-side; no plaintext password is stored in the database or `.env`. Roles and worker identity come from server configuration and the linked worker record, not from request fields. The demo worker token is scoped to that worker's ID. Demo mode requires a non-empty `SECRET_KEY`.
- Issued JWTs use HS256 and require `sub`, `iat`, `exp`, `iss`, and `aud`; the configured issuer and audience are validated on every protected request. Tokens also include the trusted `role`, `accountId`, and, for workers, `workerId`; supervisor tokens may include `projectIds`.

The API implements `POST /api/v1/auth/token` and authenticated `GET /api/v1/me` for the gated development demo flow. Resource routes validate signed bearer tokens and enforce the route scopes documented below. The API does **not** implement worker OTP, admin OIDC, production identity provisioning, refresh, revocation, rate limiting, or tenant provisioning. Connect trusted production identity providers before deployment. No route accepts an unsigned role or worker ID as proof of identity.

### Roles

| Role | Access rule |
|---|---|
| `worker` | Own profile and own attendance/wages; submit and read own complaints/injury cases/claims; no access to another worker's records. |
| `site_supervisor` | Only assigned projects and explicitly delegated operational records; no sensitive grievance/medical data unless separately authorized. |
| `admin` | Administrative records within assigned organization/tenant; may triage but not automatically approve a benefit or insurance claim. |
| `claims_reviewer` | Explicitly assigned injury/claim evidence and review actions; approval/rejection actions require auditable decision metadata and must follow configured policy. |
| `agent_service` | Backend-to-agent service identity with least privilege, scoped to only the records and documents required for a user-authorized request. Never issued to the browser. |

All list, detail, update, and download routes must perform record-level authorization. Sensitive complaint categories (including harassment), medical records, phone numbers, and identity documents require data minimization, access logging, and purpose-limited retention. Do not put secrets, OTPs, raw audio, policy files, or sensitive personal data in application logs.

## 5. Shared resource schemas

These are proposed API DTOs. `required` means required for that operation, not necessarily required in every response. Server-owned IDs, audit fields, and status values cannot be overridden by an untrusted client.

### 5.1 Worker profile and registration

| Field | Type | Notes |
|---|---|---|
| `id` | string | Server-issued ID, following the current demo style such as `SHR-24018`; never client-selected on registration. |
| `name` | string | Required; trimmed; 1–120 characters. |
| `phone` | string | Required for OTP enrollment; normalized E.164, e.g. `+919876521041`. |
| `project` | string | Current Admin display field; project display name. |
| `projectId` | string/null | Proposed canonical project reference; optional until projects are persisted. |
| `role` | string | Work role/title, if supplied. |
| `employmentType` | string | E.g. `Contract worker`, `Daily wage worker`; not proof of legal classification. |
| `joined` | date/null | Current Admin field; employment start date if verified. |
| `language` | string | Preferred language code; supported values described in §10. Existing mock labels like `Hindi` map to locale codes at the API boundary. |
| `attendance` | string/null | Existing dashboard summary projection only (`Present`, `Absent`, `On leave`); canonical attendance lives in attendance records. |
| `dailyWage` | number/null | Existing UI projection in INR rupees; canonical financial records use integer paise. |
| `pendingWage` | number/null | Existing UI projection in INR rupees; derived from canonical wage records, not independently editable. |
| `registrationStatus` | string | Proposed: `Pending Verification`, `Active`, `Rejected`, `Inactive`. |
| `createdAt`, `updatedAt` | timestamp | Server-generated RFC 3339 UTC. |

Registration payload (worker-authenticated after OTP; sensitive government identifiers are deliberately not part of this shared baseline):

```json
{
  "name": "Lakshmi Devi",
  "phone": "+919876521045",
  "projectId": "PRJ-081",
  "role": "Masonry worker",
  "employmentType": "Contract worker",
  "joined": "2026-04-15",
  "language": "te-IN"
}
```

### 5.2 Attendance

| Field | Type | Notes |
|---|---|---|
| `id` | string | Server-issued attendance record ID. |
| `workerId`, `worker` | string | Stable worker ID and current display-name snapshot; reuse current Admin complaint/list naming convention. |
| `projectId`, `project` | string/null | Project reference and display name. |
| `date` | date | Work date in the worksite's local calendar. |
| `status` | enum | `Present`, `Absent`, `On leave`; preserve current Admin labels. |
| `checkIn`, `checkOut` | timestamp/null | RFC 3339 timestamps; null when not recorded. |
| `source` | enum/null | Proposed: `worker`, `supervisor`, `admin`, `import`; server/audit controlled. |
| `note` | string/null | Optional, length-limited; never a substitute for evidence. |
| `createdAt`, `updatedAt` | timestamp | Server-generated. |

Unique record rule: at most one active record per `workerId` and `date` unless a separately defined shift model is approved.

### 5.3 Wage record

| Field | Type | Notes |
|---|---|---|
| `id`, `workerId`, `worker` | string | Server ID, worker reference, display snapshot. |
| `projectId`, `project` | string/null | Project reference and display name. |
| `periodStart`, `periodEnd` | date | Inclusive payroll period. |
| `daysWorked` | number | Non-negative; no more than configured work days in the period. |
| `dailyWage` | number/null | Compatibility projection in INR rupees, matching existing demo data. |
| `grossAmountPaise` | integer | Non-negative amount in INR paise; canonical money representation. |
| `deductionsPaise` | integer | Non-negative, itemized and authorized; do not infer deductions. |
| `netAmountPaise` | integer | `grossAmountPaise - deductionsPaise`, subject to approved adjustments. |
| `amountPaidPaise`, `amountPendingPaise` | integer | Amounts in INR paise; pending amount must not be negative. |
| `pendingWage` | number/null | Legacy UI projection in rupees, derived from `amountPendingPaise / 100`. |
| `currency` | string | `INR`. |
| `status` | enum | Proposed: `Pending`, `Partially Paid`, `Paid`, `Disputed`. |
| `paidAt` | timestamp/null | Present when a payment is recorded. |
| `createdAt`, `updatedAt` | timestamp | Server-generated. |

Never use binary floating-point for persisted money. Clients display paise values as rupees with two decimal places. Wage records are protected personal data; aggregate views must not leak other workers' records.

### 5.4 Complaint / grievance

Reuse the Admin demo shape where possible:

| Field | Type | Notes |
|---|---|---|
| `id` | string | Server-issued ID, display style e.g. `CMP-2026-0418`. |
| `workerId` | string | Server-derived from authenticated worker for worker submissions. |
| `worker` | string | Read-only display-name snapshot for current Admin tables. |
| `category` | string | Current categories include `Wage discrepancy`, `Delayed salary`, `Workplace safety`, `Harassment`, `Attendance discrepancy`; backend owns allowed list and may extend it. |
| `description` | string | Required, trimmed, length-limited (1–10,000 characters). |
| `date` | date | Server submission date; client cannot backdate this field. |
| `priority` | enum | `Low`, `Medium`, `High`, `Urgent`; initial value may be triaged by authorized staff, not by an AI decision. |
| `status` | enum | Preserve current values: `Pending`, `Under Review`, `Resolved`. |
| `evidence` | boolean | Current UI compatibility flag; true only if at least one authorized evidence reference exists. |
| `evidenceFiles` | array | Proposed metadata references; never expose storage credentials or public unrestricted URLs. |
| `analysis` | string/null | Existing demo field; if AI-generated, mark preliminary and include provenance/review flags. |
| `createdAt`, `updatedAt` | timestamp | Server-generated. |

Status transitions must be recorded with actor, timestamp, previous/new status, and optional reason. Worker access is limited to their own complaint. For sensitive categories, the backend must apply restricted reviewer visibility and not expose the reporter to unauthorized employer users.

### 5.5 Injury case and insurance claim

Reuse the current injury demo names while distinguishing reported facts from review conclusions.

**Injury case fields:** `id`, `workerId`, `worker`, `employer`, `worksite`, `role`, `employmentType`, `joined`, `injuryType`, `severity`, `incidentDate`, `treatment`, `caseStatus`, `emergency`, `description`, `policyDocuments`, `potentialRoutes`, `supportingEvidence`, `missingDocuments`, `preparationSteps`, `verificationStatus`, `createdAt`, `updatedAt`.

- `severity`: `Critical`, `Serious`, `Moderate`, `Minor` (existing Admin labels).
- `caseStatus`: `Awaiting Verification`, `Under Investigation`, `Verified`, `Closed`; the backend must define valid transitions. `Verified` means only the specified case facts/documents were reviewed; it does not mean coverage or eligibility.
- `treatment` is a worker/reviewer-supplied description, not a medical diagnosis.
- `emergency` is a triage flag. Emergency guidance must direct a person to local emergency services; it is not an AI decision.
- Arrays may initially use the current demo's strings. When documents are implemented, use opaque `evidenceFiles` IDs and metadata rather than inline file bytes.
- `potentialRoutes` may contain `esi`, `employee-compensation`, `ap-bocw`, `employer-accident`, `personal-accident`; this is a route to review, never a coverage result.

**Insurance claim fields:** `id`, `caseId`, `routeId`, `routeName`, `estimate`, `estimateIsProvisional`, `submitted`, `documents`, `status`, `followUp`, `createdAt`, `updatedAt`.

- `estimate` is nullable; when present it is an integer INR paise amount and must have `estimateIsProvisional: true` until a qualified reviewer verifies applicable terms and evidence. Do not present an estimate as an entitlement.
- `submitted` is a date or null.
- Preserve current claim statuses: `Documents Needed`, `Draft`, `Submitted`, `Under Review`, `Follow-up Required`, `Approved`, `Rejected`.
- Approval/rejection requires an authorized `claims_reviewer`, decision reason, timestamp, and supporting reference. A generic admin or AI service cannot approve/reject.
- Policy/coverage verification is separate from case verification and claim status.

### 5.6 Policy document metadata

Reuse current Policy Knowledge Base fields: `id`, `title`, `issuer`, `category` (`government` / `private`), `policyType`, `workerCategories`, `effectiveDate`, `expiryDate`, `lastVerifiedAt`, `sourceCheckedAt`, `sourceUrl`, `sourceLabel`, `sourceType`, `verificationStatus`, `version`, `employer`, `overview`, `eligibility`, `benefits`, `exclusions`, `claimProcedure`, `requiredDocuments`, `clauses`, `indexedAt`, `updatedAt`, `relatedRoutes`.

- `sourceType` distinguishes official source reference, employer-uploaded record, and fictional/demo record.
- `verificationStatus` distinguishes pending verification, source checked but text not reviewed, verified official text, and employer document reviewed. A reachable source URL alone is not verification of policy text, coverage, or eligibility.
- `lastVerifiedAt` is set only by an authorized human review of the document/version. `sourceCheckedAt` records only a source-link check.
- `indexedAt` remains null until backend indexing has actually completed; a metadata upload must not imply RAG indexing.
- Store file content through approved private object storage and expose opaque file IDs/authorized download routes, never raw provider credentials or permanent public URLs.
- Do not infer a worker's coverage from a policy document, employer name, project assignment, or possible route.

### 5.7 AI assistant request / response

AI output is advisory and must include language, request ID, provenance, uncertainty, citations where used, and a human-review indicator.

```json
{
  "message": "My wages for last month look short. What should I check?",
  "language": "te-IN-x-tenglish",
  "inputMode": "text",
  "context": {
    "workerId": "SHR-24019",
    "complaintId": null,
    "injuryCaseId": null
  },
  "consent": {
    "usePersonalRecords": false,
    "retainAudio": false
  }
}
```

Proposed response:

```json
{
  "data": {
    "requestId": "air_01JEXAMPLE",
    "reply": "Mee wage statement, attendance days, and overtime approval ni compare cheyyandi. Records mismatch ayithe grievance submit cheyyachu.",
    "language": "te-IN-x-tenglish",
    "inputMode": "text",
    "detectedIntent": "wage_question",
    "citations": [],
    "suggestedActions": [
      {
        "type": "review_record",
        "label": "Compare wage statement with attendance"
      }
    ],
    "requiresHumanReview": true,
    "preliminary": true,
    "disclaimer": "This is general assistance, not a legal decision or confirmation of benefits."
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

`context` references are optional and must be authorized against the signed-in user before the agent sees their content. Citations contain policy/document IDs, title/version, and page/section when available; do not invent citations. Redact unnecessary identifiers before model calls.

## 6. Proposed endpoint inventory

Rows marked **Implemented** are currently available in the FastAPI backend. All other `/api/v1/...` rows remain **proposed**.

| Method and path | State | Access / owner | Request fields | Response fields |
|---|---|---|---|---|
| `GET /health` | **Implemented** | Public / Backend | None | Existing `status` (`ok`) |
| `POST /api/v1/auth/token` | **Implemented (development demo only)** | Public; only when `APP_ENV=development` and `DEMO_AUTH_ENABLED=true` / Backend | `username`, `password` | `accessToken`, `tokenType`, `expiresIn` (seconds), minimal `user` |
| `POST /api/v1/auth/worker/otp/request` | Proposed | Public; rate-limited / Backend | `phone`, `language` | `challengeId`, `expiresInSeconds`; never returns OTP |
| `POST /api/v1/auth/worker/otp/verify` | Proposed | Public with challenge / Backend | `challengeId`, `code` | `accessToken`, `tokenType`, `expiresInSeconds`, minimal `worker` or `registrationRequired` |
| `GET /api/v1/me` | **Implemented** | Any authenticated role / Backend | Bearer token | `id`, `role`, optional `workerId`, `language`, scoped `projectIds` |
| `POST /api/v1/workers/registrations` | Proposed | Worker OTP-authenticated / Backend | Registration fields from §5.1 | Worker resource, `registrationStatus` |
| `GET /api/v1/workers` | Implemented | `admin`, assigned `site_supervisor` / Backend | `page`, `pageSize`, `search`, `projectId`, `registrationStatus` | Paginated worker resources |
| `POST /api/v1/workers` | Implemented | `admin` / Backend | Registration/profile fields; server ignores `id`, derived wage/attendance | Created worker resource |
| `GET /api/v1/workers/{workerId}` | Implemented | Own worker or authorized staff / Backend | Path ID | Worker profile |
| `PATCH /api/v1/workers/{workerId}` | Proposed | Own worker for allowed fields; staff for delegated fields / Backend | Allowlisted mutable profile fields; optional `expectedUpdatedAt` | Updated worker profile |
| `GET /api/v1/attendance` | Implemented | Own worker or authorized staff / Backend | `workerId`, `projectId`, `from`, `to`, `status`, pagination | Paginated attendance records |
| `POST /api/v1/attendance` | Implemented | `admin`, assigned `site_supervisor` / Backend | `workerId`, `projectId`, `date`, `status`, optional check-in/out and note | Created attendance record |
| `PATCH /api/v1/attendance/{attendanceId}` | Proposed | Authorized staff / Backend | Allowlisted attendance fields, change reason | Updated attendance record and audit metadata |
| `GET /api/v1/wages` | Implemented | Own worker or `admin` / Backend | `workerId`, `projectId`, `periodStart`, `periodEnd`, `status`, pagination | Paginated wage records and filtered totals |
| `GET /api/v1/workers/{workerId}/wages` | Implemented | Own worker or `admin` / Backend | `from`, `to`, pagination | Paginated wage records and derived totals |
| `POST /api/v1/wages` | Implemented | `admin` / Backend | Worker/project, period, paise amounts, days, currency | Created wage record |
| `POST /api/v1/complaints` | Implemented | Authenticated worker / Backend | `Idempotency-Key` header; `category`, `description`, optional empty `evidenceFiles` | Complaint with token-derived `workerId`, server-set `date` and `status` |
| `GET /api/v1/complaints` | Implemented | Own worker or `admin` / Backend | `status`, `category`, `priority`, `projectId`, date range, pagination | Paginated complaints; reporter-scoped for workers |
| `GET /api/v1/complaints/{complaintId}` | Implemented | Reporter or `admin` / Backend | Path ID | Complaint and status history; empty evidence references until upload support exists |
| `PATCH /api/v1/complaints/{complaintId}/status` | Implemented | `admin` (until a grievance reviewer role is defined) / Backend | `status`, `reason` | Updated complaint and append-only status history |
| `POST /api/v1/injury-cases` | Proposed | Authenticated worker or authorized site staff / Backend | Injury report fields; worker identity derived for worker role | Case with server ID/status and verification state |
| `GET /api/v1/injury-cases` | Proposed | Own worker or authorized reviewer / Backend | `caseStatus`, `severity`, `projectId`, date range, pagination | Paginated injury cases |
| `GET /api/v1/injury-cases/{caseId}` | Proposed | Worker on case or authorized reviewer / Backend | Path ID | Injury case, authorized evidence metadata, linked claims |
| `PATCH /api/v1/injury-cases/{caseId}/status` | Proposed | `admin`, `claims_reviewer` / Backend | `caseStatus`, `reason`, concurrency token | Updated case and audit event |
| `POST /api/v1/insurance-claims` | Proposed | Worker for own case or `claims_reviewer` / Backend | `caseId`, `routeId`, documents, optional provisional estimate | Claim with server ID/status, nullable estimate |
| `GET /api/v1/insurance-claims` | Proposed | Own worker or authorized claims staff / Backend | `caseId`, `status`, `routeId`, pagination | Paginated claims |
| `GET /api/v1/insurance-claims/{claimId}` | Proposed | Worker on claim or authorized reviewer / Backend | Path ID | Claim, authorized documents, audit events |
| `PATCH /api/v1/insurance-claims/{claimId}/status` | Proposed | `claims_reviewer`; approval/rejection restricted | `status`, `reason`, evidence references, concurrency token | Updated claim and immutable decision/audit event |
| `GET /api/v1/policies` | Proposed | Authenticated; private metadata scoped to organization | `query`, `category`, `issuer`, `workerCategory`, `verificationStatus`, `activeOn`, pagination | Paginated policy metadata |
| `GET /api/v1/policies/{policyId}` | Proposed | Authenticated; private records scoped to organization | Path ID | Policy metadata and explicitly recorded verified text/clauses only |
| `POST /api/v1/policies` | Proposed | `admin` | `multipart/form-data`: `metadata` (JSON string) and `file` (PDF); validate type/size | Policy metadata, `fileId`, initial verification/index state |
| `PATCH /api/v1/policies/{policyId}/verification` | Proposed | Authorized policy reviewer | `verificationStatus`, `reviewNote`, `version` | Updated verification metadata and audit event |
| `GET /api/v1/policies/{policyId}/file` | Proposed | Authorized user | Path ID | Short-lived authorized file response/redirect |
| `POST /api/v1/agents/assistant/messages` | Proposed | Authenticated; agent invoked via backend / Agent + Backend | §5.7 request | §5.7 preliminary assistant response |
| `POST /api/v1/agents/eligibility-assessments` | Proposed | Authenticated; assigned claim case; backend authorizes agent | `injuryCaseId`, `policyIds`, `language`, consent/context | `assessmentId`, candidate routes, evidence references, missing records, confidence/limits, `preliminary: true`, `requiresHumanReview: true` |
| `POST /api/v1/agents/voice/transcriptions` | Proposed | Authenticated, consent required / Agent + Backend | `multipart/form-data`: `audio`, `languageHint`, `retainAudio` | `transcript`, `language`, `confidence` (nullable), `requestId`; no transcript is guaranteed |
| `POST /api/v1/agents/voice/speech` | Proposed | Authenticated / Agent + Backend | `text`, `language`, optional `voice` | Audio bytes with declared media type, or a short-lived `audioUrl`; chosen transport is an integration decision |

### Endpoint behavior requirements

- Worker IDs in worker-submitted payloads are ignored or rejected; identity comes from the token.
- `PATCH` routes update only allowlisted fields and write an audit event.
- Status routes reject unsupported transitions with `409` or `422`; do not silently accept unknown values.
- A complaint/injury/claim `GET` must not reveal evidence metadata when the caller lacks evidence permission.
- Policy uploads are not considered verified or indexed on upload.
- APIs must not return provider API keys, access tokens in logs, database connection strings, or unrestricted storage URLs.
- Complaint statuses currently transition only `Pending` → `Under Review` → `Resolved`; resolved complaints cannot be reopened through this endpoint.
- Complaint evidence IDs are accepted only as an empty list until an evidence upload/reference subsystem is implemented; non-empty lists are rejected.
- `site_supervisor` route checks use the signed `projectIds` claim. No project registry or project-assignment management endpoint exists yet.
- Wage access currently supports `admin` and the owning `worker`; a separate payroll role and organizational tenant scopes are not yet provisioned.

## 7. Example domain requests and responses

Examples use synthetic identifiers and data. Proposed responses are illustrative contract shapes, not live API output.

### 7.1 Worker registration

`POST /api/v1/workers/registrations`

```json
{
  "name": "Lakshmi Devi",
  "phone": "+919876521045",
  "projectId": "PRJ-081",
  "role": "Masonry worker",
  "employmentType": "Contract worker",
  "joined": "2026-04-15",
  "language": "te-IN"
}
```

```json
{
  "data": {
    "id": "SHR-24120",
    "name": "Lakshmi Devi",
    "phone": "+919876521045",
    "project": "Jaipur Ring Road",
    "projectId": "PRJ-081",
    "role": "Masonry worker",
    "employmentType": "Contract worker",
    "joined": "2026-04-15",
    "language": "te-IN",
    "registrationStatus": "Pending Verification",
    "createdAt": "2026-12-29T16:23:00Z",
    "updatedAt": "2026-12-29T16:23:00Z"
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

### 7.2 Complaint submission and status update

`POST /api/v1/complaints` (worker bearer token determines `workerId`; include
the required `Idempotency-Key` header):

```json
{
  "category": "Wage discrepancy",
  "description": "Two approved overtime shifts are missing from my wage statement.",
  "evidenceFiles": []
}
```

```json
{
  "data": {
    "id": "CMP-2026-0419",
    "workerId": "SHR-24019",
    "worker": "Ramesh Yadav",
    "category": "Wage discrepancy",
    "description": "Two approved overtime shifts are missing from my wage statement.",
    "date": "2026-12-29",
    "priority": "Medium",
    "status": "Pending",
    "evidence": false,
    "evidenceFiles": [],
    "analysis": null,
    "createdAt": "2026-12-29T16:23:00Z",
    "updatedAt": "2026-12-29T16:23:00Z"
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

`PATCH /api/v1/complaints/CMP-2026-0419/status`:

```json
{
  "status": "Under Review",
  "reason": "Assigned to the authorized grievance review queue."
}
```

Expected response: the updated complaint with `status: "Under Review"` and an audit event identifying the authorized actor and timestamp. The client must refresh/replace the matching complaint only.

### 7.3 Attendance and wage records

`POST /api/v1/attendance`:

```json
{
  "workerId": "SHR-24019",
  "projectId": "PRJ-081",
  "date": "2026-12-29",
  "status": "Present",
  "checkIn": "2026-12-29T03:30:00Z",
  "checkOut": null,
  "note": null
}
```

`POST /api/v1/wages`:

```json
{
  "workerId": "SHR-24019",
  "projectId": "PRJ-081",
  "periodStart": "2026-12-01",
  "periodEnd": "2026-12-31",
  "daysWorked": 24,
  "grossAmountPaise": 2040000,
  "deductionsPaise": 0,
  "netAmountPaise": 2040000,
  "amountPaidPaise": 1700000,
  "amountPendingPaise": 340000,
  "currency": "INR"
}
```

Responses contain their created records using the standard `data`/`meta` envelope. The Admin's current `dailyWage` and `pendingWage` display values are derived rupee projections; they are not a second source of truth.

### 7.4 Injury report and claim

`POST /api/v1/injury-cases` (worker identity derived from token):

```json
{
  "employer": "Kaveri Infrastructure Pvt. Ltd.",
  "worksite": "Vijayawada Canal Modernisation, Andhra Pradesh",
  "role": "Scaffolding technician",
  "employmentType": "Contract worker",
  "injuryType": "Fall from height",
  "severity": "Critical",
  "incidentDate": "2026-12-27",
  "treatment": "Hospitalised",
  "emergency": true,
  "description": "I fell from a temporary platform while securing formwork.",
  "supportingEvidence": []
}
```

```json
{
  "data": {
    "id": "INJ-2026-0085",
    "workerId": "SHR-24102",
    "worker": "Ravi Prakash",
    "employer": "Kaveri Infrastructure Pvt. Ltd.",
    "worksite": "Vijayawada Canal Modernisation, Andhra Pradesh",
    "injuryType": "Fall from height",
    "severity": "Critical",
    "incidentDate": "2026-12-27",
    "treatment": "Hospitalised",
    "caseStatus": "Awaiting Verification",
    "emergency": true,
    "description": "I fell from a temporary platform while securing formwork.",
    "potentialRoutes": [],
    "verificationStatus": "Documents pending verification",
    "createdAt": "2026-12-29T16:23:00Z",
    "updatedAt": "2026-12-29T16:23:00Z"
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

`POST /api/v1/insurance-claims`:

```json
{
  "caseId": "INJ-2026-0085",
  "routeId": "employee-compensation",
  "documents": [],
  "estimate": null,
  "estimateIsProvisional": true
}
```

Expected response: a server-issued claim `id`, the linked `caseId`/`routeId`, `status: "Documents Needed"` (or a server-selected valid initial status), `submitted: null`, missing/required document references, nullable provisional estimate, and audit timestamps. This is not a coverage or eligibility confirmation.

### 7.5 Policy retrieval

`GET /api/v1/policies?category=government&verificationStatus=Pending%20verification&page=1&pageSize=25`

Expected record fields follow §5.6. A government source record may return `verificationStatus: "Source checked · text not reviewed"` and empty/unreviewed terms. The API must not synthesize clauses, eligibility requirements, benefits, or claim instructions from the source title alone.

### 7.6 AI preliminary assessment

`POST /api/v1/agents/eligibility-assessments`:

```json
{
  "injuryCaseId": "INJ-2026-0085",
  "policyIds": ["employee-compensation", "employer-accident"],
  "language": "en-IN",
  "consent": {
    "usePersonalRecords": true
  }
}
```

Expected response fields:

```json
{
  "data": {
    "assessmentId": "assess_01JEXAMPLE",
    "injuryCaseId": "INJ-2026-0085",
    "candidateRoutes": [
      {
        "routeId": "employee-compensation",
        "finding": "Potential route for qualified review; facts and current law require verification.",
        "supportingEvidenceIds": [],
        "missingDocuments": ["Verified employment record", "Medical treatment summary"],
        "citations": []
      }
    ],
    "preliminary": true,
    "requiresHumanReview": true,
    "decision": null
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

An empty citation list is valid when no verified source text was retrieved. The AI response must never use `decision: "approved"` or represent an estimate as guaranteed.

## 8. Language and voice handling

### Contract values

- Telugu (India): `te-IN`
- English (India): `en-IN`
- Telugu-English code-mixed/Tenglish: `te-IN-x-tenglish` (private-use BCP 47 tag agreed for this project)
- Preserve exact user wording and input script. For Tenglish, accept Romanized Telugu mixed with English; do not silently transliterate or translate stored complaint/legal evidence.
- The worker profile's `language` is a preference. Each AI request may override it for one response.
- Transcription may return `language: null` or a confidence value of null when detection is uncertain. Offer correction; do not treat speech recognition as authoritative evidence.
- AI output should match the requested language where supported, retain names/IDs/numbers accurately, and return source citations in a language-independent structure.
- Error messages may include a `message` in the requested language in a later additive field; `code` and `details` stay stable for client logic.

### Voice privacy and media

- Voice upload is an optional proposed service, not an existing backend capability.
- Require clear consent before recording/sending; make audio retention opt-in, time-limited, and configurable. Default `retainAudio` to false.
- Validate media type, duration, and size server-side. Do not log audio bytes or store recordings by default.
- For an emergency utterance, return clear local emergency guidance and human contact options; do not wait on an AI response as emergency dispatch.

## 9. Validation and error format

All new v1 errors use HTTP status plus:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are invalid.",
    "details": [
      {
        "field": "phone",
        "reason": "Use a valid international phone number."
      }
    ]
  },
  "meta": {
    "requestId": "req_01JEXAMPLE",
    "timestamp": "2026-12-29T16:23:00Z"
  }
}
```

| HTTP | Stable error codes (examples) | Use |
|---|---|---|
| `400` | `INVALID_REQUEST`, `INVALID_STATUS_TRANSITION` | Malformed request or forbidden state transition. |
| `401` | `AUTHENTICATION_REQUIRED`, `TOKEN_EXPIRED`, `OTP_INVALID` | Missing/invalid authentication. |
| `403` | `FORBIDDEN`, `CONSENT_REQUIRED` | Authenticated but not authorized or missing required consent. |
| `404` | `NOT_FOUND` | Resource not found or intentionally hidden by access policy. |
| `409` | `CONFLICT`, `IDEMPOTENCY_CONFLICT`, `VERSION_CONFLICT` | Duplicate, stale update, or concurrent modification. |
| `413` | `PAYLOAD_TOO_LARGE` | Upload exceeds configured limit. |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | Unsupported upload/media format. |
| `422` | `VALIDATION_ERROR` | Field-level validation errors. |
| `429` | `RATE_LIMITED` | OTP/AI/API rate limit. May include `Retry-After`. |
| `500` | `INTERNAL_ERROR` | Generic response only; no stack trace or secrets. |
| `503` | `DEPENDENCY_UNAVAILABLE` | Temporary database/AI/provider outage. |

Validation rules:

- Reject unknown enum values; never coerce an invalid complaint, injury, claim, or policy status into success.
- Trim text fields; reject blank required text; enforce maximum lengths and request body/upload limits.
- Validate dates and `periodStart <= periodEnd`; validate non-negative integers for money in paise and check arithmetic.
- Validate path IDs and references exist and are accessible to the caller.
- Restrict update payloads to allowlisted fields; ignore or reject server-owned fields such as IDs, audit actors, timestamps, role, and derived totals.
- Use idempotency keys for retriable creates and return the original result for a safe retry.
- Return only safe, actionable error details; never include SQL, stack traces, secrets, OTP codes, or private record contents in generic errors.

## 10. Status, audit and data lifecycle

- Keep current UI-facing complaint, injury, and claim labels from §5; any future enum migration must be versioned and coordinated.
- Store status history as append-only audit events: resource ID/type, prior status, new status, actor ID/role, timestamp, reason, request ID.
- A status change response should return the full updated resource (or explicitly documented partial result), so UIs update only the targeted record and its summary counters.
- Audit events are not editable by the dashboard. Define retention and deletion rules for personal, medical, grievance, and voice data before production.
- The API does not claim that a record is legally verified because it is present in the database. Keep verification metadata, human reviewer, source/version, and timestamps separate.

## 11. Frontend and agent integration responsibilities

1. Both dashboards configure `VITE_API_BASE_URL` and call `/api/v1` via a service module; keep demo adapters clearly separate until each route is implemented.
2. Use server-issued IDs and authoritative response records. Do not derive identity or role from editable browser state.
3. Admin lists use pagination/filter parameters rather than downloading all worker/medical records. Worker calls are always scoped by backend identity.
4. Map the existing UI view models without changing the domain meaning:
   - Worker: `dailyWage` and `pendingWage` are rupee display projections of paise values.
   - Complaints: retain `worker`, `workerId`, `date`, `status`, `evidence`, and `analysis` where useful; `analysis` is preliminary if AI-generated.
   - Injury/claims: retain the current `caseStatus`, `verificationStatus`, `routeId`, `estimate`, `documents`, and `followUp` display structure, but distinguish record verification, policy coverage, eligibility assessment, and claim decision.
   - Policies: preserve source and verification metadata; do not replace missing official text with inferred summaries.
5. Backend owns persistence and authorization. Agent workstream owns prompt/orchestration and cites inputs; backend mediates model access and validates user access before sending data.
6. On network errors, show an explicit unsaved/error state. Do not report a localStorage/demo update as backend success.

## 12. API configuration and CORS

- Admin and Worker Vite environments both use `VITE_API_BASE_URL=http://localhost:8000` for local work, as currently present in their example env files.
- The configured local backend CORS allowlist already includes both localhost dashboard origins. Production must use exact HTTPS origins; do not enable wildcard origins with credentials.
- `GEMINI_API_KEY`, `SECRET_KEY`, and database credentials remain server-only. Browser environment variables are public and must never contain secrets.
- Production API origin, TLS termination, cookie policy (if cookies are adopted), and tenant/organization boundary must be specified per deployment.

## 13. Implementation readiness checklist

- [ ] Backend team accepts this v1 contract and confirms ownership of schema/OpenAPI generation.
- [x] Add development-only demo token issuance and current-user routes with signed JWT issuer/audience/expiry validation and worker-scoped identity. Demo sign-in is not production authentication.
- [ ] Connect the role-checking resource API to trusted worker OTP and admin OIDC issuers; tenant identity, refresh/revocation, rate limiting, and production identity provisioning remain unimplemented.
- [x] Add SQLAlchemy models, constraints, and isolated SQLite API tests for workers, attendance, wages, and complaints. A production schema migration workflow remains unimplemented.
- [x] Implement and document the initial worker, attendance, wage, and complaint route groups; other v1 route groups remain proposed.
- [x] Add tests for request validation, role/ownership checks, complaint status transitions and audit history, pagination, and API error envelopes.
- [ ] Frontend teams switch each service from demo adapter to API only after its endpoint is deployed and verified.
- [ ] Agent team validates language behavior, privacy/consent, grounded citations, and safe fallback behavior before enabling production requests.
- [ ] Do not label policy records verified/indexed or claims approved until the backend records the corresponding human-reviewed event.

## 14. Unresolved integration questions

These are intentionally open; they must be settled by the owners before production implementation:

1. Which identity provider will authenticate administrators, and which OTP/SMS provider and anti-abuse limits will authenticate workers?
2. What organization/tenant model governs projects, employers, cross-project admin access, and supervisor assignment?
3. Which worker fields and proofing process are legally/operationally required for registration? Sensitive government IDs are deliberately omitted until approved.
4. Who may create/correct attendance and payroll records, and what is the authoritative wage import/payment source?
5. What are the official complaint categories, priority assignment policy, sensitive-grievance access rules, and status transition matrix?
6. Which roles can verify injury facts, view medical documents, submit claims, and approve/reject a claim? What decision audit fields are mandatory?
7. Which private file-storage provider, maximum file size/type, malware scanning, retention schedule, and signed-download strategy will be used?
8. Which policy sources and exact versions will be reviewed, by whom, and what constitutes `verified official text` versus an employer-reviewed document?
9. Which speech-to-text/text-to-speech provider(s), supported audio formats/limits, retention controls, and latency targets are required?
10. Is `te-IN-x-tenglish` acceptable for all clients, or should the project use an explicit `languageMode: "tenglish"` field alongside `language: "te-IN"`?
11. What monetary rounding/tax/deduction conventions and wage period rules apply to the real payroll system?
12. Should API success always use the `data`/`meta` envelope, and which concurrency mechanism will be standardized: ETags/`If-Match` or `expectedUpdatedAt`?
