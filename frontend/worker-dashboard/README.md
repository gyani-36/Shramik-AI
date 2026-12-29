# Shramik AI · Worker Dashboard

Responsive worker-portal interface built with React, Vite, Tailwind CSS, and
lucide-react. Its visual tokens and layout follow the Admin Dashboard.

## Run locally

From the repository root in PowerShell:

```powershell
npm --prefix frontend/worker-dashboard install
npm --prefix frontend/worker-dashboard run dev
```

The Vite development server uses port `5174`. Set `VITE_API_BASE_URL` in the
worker dashboard's local environment when the backend is hosted elsewhere.
The default base URL is `http://localhost:8000`.

## Integration status

The only backend route currently implemented in this repository is `GET
/health`. The worker dashboard uses it to report backend reachability; a
healthy response does not mean worker records or writes are integrated.
There is no `docs/api-contract.md` in the repository and no implemented worker
identity, authentication, profile, attendance, wage, complaint, evidence,
injury, welfare, or notification API. The backend has no registered routers,
worker models, or complaint lifecycle yet.

Consequently:

- All profile, wage, attendance, and complaint status data in the UI is
  synthetic and explicitly labelled as sample/demo data.
- The complaint form validates and previews a draft. Confirmation surfaces
  that submission is unavailable; it does not create an ID, persist a record,
  or upload evidence.
- Selected evidence and assistant transcripts stay in page memory only.
- The voice input uses the browser's Web Speech recognition interface when
  available. Browser support and speech-provider handling vary. No AI response
  service, text-to-speech provider, or audio playback is configured.
- The assistant does not send messages to a server or fabricate AI answers.
- Worker authentication and authorization are not implemented. Do not use
  this demo for real worker or sensitive medical information.
- No verified welfare-scheme or legal-policy source is configured, so the UI
  intentionally does not make benefit or eligibility claims.

To complete shared Admin/Worker workflows, the backend/API contract must first
define authenticated worker identity, record ownership, read/write APIs,
complaint and injury lifecycles, evidence handling, and notification updates.
Do not add client calls for undocumented endpoints.

## Validate

```powershell
npm --prefix frontend/worker-dashboard run lint
npm --prefix frontend/worker-dashboard run build
```
