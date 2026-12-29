# Person 3–Person 4 AI Backend Contract (Proposed v1)

This is an AI-layer contract proposal, not a change to an existing API. The
backend currently exposes only `GET /health`; it has no worker request route,
domain request schemas, or complaint/evidence persistence model. Person 4
should confirm the open questions below before wiring this into a public route.

## Current architecture and integration boundary

- `app.main` creates FastAPI and exposes `/health`. `app.api` is empty.
- `app.schemas` and `app.models` contain only empty package initializers.
- `app.database.session` creates a SQLAlchemy engine/session from existing
  settings; it does not define domain models or persist AI results.
- `app.config.Settings` loads the Gemini key and database settings from
  environment/`.env`. The AI layer must not return or log credential values.
- `app.agents.base.GeminiAgent` owns Gemini JSON generation, environment-based
  credentials, JSON parsing, and structured upstream errors.
- `LanguageAgent` detects language and intent; `ComplaintAgent`, `WageAgent`,
  and `SafetyAgent` classify their respective requests; `EvidenceAgent`
  interprets supplied metadata/already-extracted text; `ComplianceAgent`
  provides preliminary issue spotting; and `ReportAgent` drafts structured
  reports. `VoiceAgent` is text response only. `AIOrchestrator.handle_query`
  preserves the legacy `{ok, agent, data, error}` envelope.
- The frontend includes synthetic complaint, evidence-presence, compliance
  insight, and CSV-report examples. These are mock/demo data and not backend
  processing. The Person 3 document processor can extract embedded PDF text
  and OCR supported PDFs/images when native Tesseract and English/Telugu
language data are installed. Internal STT/TTS foundation modules are also
implemented, but native engine runtime remains unverified. There is still
no public file/audio upload route or automatic OCR/voice integration.

The AI contract is synchronous, request-scoped, JSON-compatible, and
stateless. Authentication, session ownership, evidence access, database
transactions, and persistence remain responsibilities of FastAPI/backend
routes. The contract does not require or imply a particular route or database
schema.

## Context minimization and privacy

Both `handle_request` and legacy `handle_query` provide the Language Agent
only `preferred_language` (when supplied), in addition to the worker message
needed for language and intent detection. They do not forward wage details,
evidence references/text, or other context fields to the Language Agent.
Worker messages are still sent to Gemini and should not contain unnecessary
personal information.

The orchestrator projects context before calling a specialist:

- Complaint: `employer_name`, `industry`, `employment_type`, `jurisdiction`.
- Wage: `expected_amount`, `received_amount`, `currency`, `pay_period`.
- Safety: `hazard`, `hazard_type`, `incident_location`, `incident_date`,
  `injury_details`, `immediate_danger`.
- Evidence: context is empty; authorized evidence references are passed through
  the dedicated typed `AIRequest.evidence_references` field and then the
  dedicated evidence argument, where metadata and already-extracted text are
  needed for interpretation. Generic `context.evidence_references` values are
  ignored and are never forwarded to EvidenceAgent.
- Compliance: `jurisdiction`, employer/industry/employment context, worker
  type, and relevant wage amounts/currency/pay period.
- Report: prior analyses, filtered wage details, and evidence IDs/document
  types. Evidence metadata and extracted text are not needed by this agent.
- Text response: preferred language is passed separately; context is empty.

Unknown context keys are dropped by the orchestrator. The API route remains
responsible for minimizing the worker message itself and for sending only
authorized, relevant evidence material to the evidence specialist.

## Proposed request

The route should validate and authorize the request before calling
`AIOrchestrator.handle_request`. The request model is represented by
`AIRequest` in `app.agents.contracts`.

```json
{
  "worker_message": "Naku February overtime wages raledu",
  "preferred_language": "Tenglish",
  "conversation_id": "opaque-session-id",
  "wage_details": {
    "expected_amount": "12000",
    "received_amount": "10000",
    "currency": "INR",
    "pay_period": "2026-02"
  },
  "evidence_references": [
    {
      "reference_id": "opaque-evidence-id",
      "document_type": "wage_statement",
      "metadata": {"uploaded_at": "2026-03-01"},
      "extracted_text": "Authorized, already-extracted text only"
    }
  ],
  "context": {}
}
```

`worker_message` is required and must contain non-whitespace text.
`preferred_language`, `conversation_id`, `wage_details`,
`evidence_references`, and `context` are optional. Language is a preference,
not proof that language detection succeeded. Additional languages may be
accepted as ordinary strings; the initial supported set is Telugu, English,
and Tenglish. `conversation_id` is not currently consumed by the orchestrator;
the route must enforce ownership and manage any history/persistence itself.

Evidence references must be supplied through the dedicated typed
`AIRequest.evidence_references` field. Generic `context.evidence_references`
is not an accepted input and is ignored by the orchestrator. Before constructing
the AI request, the route must authorize each reference against the
authenticated worker/conversation and include only authorized identifiers,
metadata, and already-extracted text from the standalone document processor.
The processor accepts PDF, JPEG, PNG, TIFF, and BMP bytes, extracts searchable
PDF text, and can OCR scanned PDF pages and images if Tesseract plus `eng` and
`tel` language data are installed. It returns extraction provenance and does
not send raw files to Gemini. The OCR status used by EvidenceAgent comes from
a private, non-serialized marker set by the processor helper; editable
`document_processing` metadata cannot establish OCR provenance and is removed
from the Gemini prompt. Internal callers should preserve the helper-created
`EvidenceReference` instance when building `AIRequest`; JSON serialization
intentionally drops the trusted marker. Native installation requirements are
described in `OCR_SETUP.md`. The AI layer does not establish evidence
ownership, fetch files, resolve URLs, inspect raw images, or expose a public
upload route. Extracted text must be authorized and supplied through
`EvidenceReference.extracted_text`.

`prior_analyses` must come from trusted server-side results produced for the
authorized conversation; it must never be accepted directly from client input.
The current `AIRequest.context` is an arbitrary dictionary and does not encode
or prove provenance. Therefore, Person 4 must strip `prior_analyses` from
client-supplied context and inject only results retrieved or produced on the
server after validating conversation ownership. No such provenance mechanism
or internal-only request field currently exists in this AI layer. The exact
server-side handoff mechanism for consolidated reports remains an integration
decision; until it is defined, callers must not pass client-provided analyses
to `ReportAgent`.

## Proposed response

`AIOrchestrator.handle_request` returns a JSON-compatible dictionary matching
`AIResponse` in `app.agents.contracts`. Optional values are omitted from the
serialized response when not applicable.

```json
{
  "contract_version": "1",
  "success": true,
  "detected_language": "Tenglish",
  "detected_intent": "wage",
  "agent_type": "wage",
  "extracted_entities": {},
  "wage_analysis": {
    "status": "underpaid",
    "difference": "2000",
    "currency": "INR"
  },
  "missing_information": [],
  "worker_response": "Your reported amounts differ by INR 2000. Please verify the pay period and records."
}
```

The optional response sections are `complaint_category`, `extracted_entities`,
`wage_analysis`, `safety_analysis`, `compliance_analysis`,
`evidence_analysis`, `missing_information`, `worker_response`, and `report`.
Only fields relevant to the routed intent are populated. On an invalid request
or agent failure, `success` is false and `error` contains a stable `code` and
safe `message`; no API key or raw upstream exception is returned. A
clarification request is a successful response with `worker_response` set and
`missing_information` populated, and does not invoke unrelated agents.

For generated reports, facts must be separated into:

- `worker_provided_information`: an object containing the worker message and
  any supplied wage details/evidence references used to prepare the report.
- `ai_generated_information`: the report model's summary, extracted facts, and
  suggested next steps. These remain AI-generated and are not independently
  verified. The top-level report fields are retained for compatibility.
- `ai_inferred_information`: prior agent analyses provided to report
  generation. The route must obtain these from trusted server-side results,
  never directly from client input.
- `verified_information`: currently always empty. `ReportAgent` rejects
  caller-supplied non-empty values because this integration has no trusted
  provenance mechanism. Model-generated text must never be placed here.

Amounts are analysis inputs, not verified payroll facts. Compliance results
are potential concerns and verification steps, not legal determinations.
Evidence results describe only supplied metadata/extracted text.

## Orchestrator compatibility

The existing `handle_query(query, context=None)` method and its legacy
`{ok, agent, data, error}` response remain available for current callers.
New integrations should use `handle_request(AIRequest | dict)` and this
contract's `success` response. No route, authentication, persistence, or
database setting needs to change to add the AI modules.

The orchestrator calls the language agent once, then only the selected
specialist. A report request may call the report agent with already available
`prior_analyses`; it does not rerun every specialist. An ambiguous
language/intent result asks the worker a clarifying question instead of
dispatching a guessed specialist.

## Questions for Person 4 before route integration

1. What route/method and request envelope should consume this proposal, and
   should the route call `handle_request` directly or adapt an existing API
   schema?
2. How will the route establish `conversation_id` ownership and provide only
   authorized evidence references/text? How will it invoke the document
   processor before constructing those references, and what is the fallback
   when native Tesseract or required language data is unavailable?
3. Which upstream source can mark facts as verified, and should verified
   information be passed into report generation or kept entirely in the
   persistence/reporting layer?
4. Are wage amount, pay-period, and evidence-reference field names compatible
   with the database/domain design that Person 4 plans?

Until confirmed, this contract stays isolated to `app.agents`; callers should
not assume it is already a public HTTP API.
