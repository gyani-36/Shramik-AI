# Person 3 Voice, TTS, and Audio Pipeline Plan

Research snapshot: 2026-12-29. Vendor voice catalogs, prices, packages, and
model licenses change; recheck them before selecting or distributing an
engine. This document distinguishes implemented source, mock-tested behavior,
and native functionality that remains unverified.

## Current status and architecture boundary

- `VoiceAgent` is the existing text-only Gemini response agent. It explicitly
  tells Gemini not to claim audio processing or generation.
- `AIOrchestrator.handle_request` runs `LanguageAgent`, then routes to one
  selected specialist. `ReportAgent` is selected for report intent; it is not
  automatically called after every specialist.
- `AIRequest` and `AIResponse` contain no audio fields. There is no public
  audio or document upload route in the current AI layer.
- `AudioProcessor`, provider-neutral STT contracts/agent, a lazy
  faster-whisper adapter, TTS contracts/agent, a lazy Piper adapter, and an
  internal `VoicePipeline` now exist under `backend/app/agents/`.
- Audio decoding and model inference were tested with mocks only. PyAV,
  faster-whisper, and Piper were not loaded for native runtime tests; no model
  or voice was downloaded. faster-whisper CPU INT8 runtime compatibility
  remains blocked/unverified under Windows Code Integrity policy.
- Audio decoding now runs in a spawned worker process; the parent terminates
  and joins that worker when its deadline expires. Audio bytes are passed
  through bounded shared memory, which is closed and unlinked on completion.
  Timeout/termination behavior is tested with a stalled mock decoder, not
  native PyAV.
- Piper writes into a bounded WAV sink. Writes exceeding the configured byte
  limit fail during synthesis, and the partial in-memory output is discarded.
  This behavior is tested with a mock Piper voice; native Piper remains
  unverified.
- The pipeline submits only the recognized transcript as `worker_message` to
  `AIOrchestrator`. It does not change `VoiceAgent`, `AIRequest`,
  `AIResponse`, or any public route. TTS is opt-in and returns binary audio
  separately from JSON metadata.
- `DocumentProcessor` is implemented as a separate in-memory document
  extractor. Searchable PDF extraction is covered with generated test
  documents. OCR tests mock Tesseract; actual Tesseract execution and English
  or Telugu OCR quality remain unverified.

Do not change `VoiceAgent` or the AI request/response contracts to add audio.
Keep speech input/output adapters separate and integrate with public routes
only through a separately approved Person 4 contract.

### Implemented voice modules and current limits

- `audio_processor.py` accepts bytes only and checks an allowlisted extension,
  content type, signature, detected container and codec, channels, sample
  rate, file size, and decoded duration. Container opening/decoding runs in a
  separate spawned process; the parent terminates and joins it when the
  deadline expires, then closes/unlinks shared memory and pipe handles. Unit
  tests exercise worker termination with a stalled fake decoder. The PyAV
  decoder is imported lazily; no real audio was decoded in this environment.
  No separate resampling stage is implemented.
- `stt_contracts.py`, `stt_agent.py`, and
  `stt_backends/faster_whisper_backend.py` provide a provider-neutral
  transcription boundary. The adapter requires an existing local model
  directory containing `model.bin`, uses `device="cpu"` and
  `compute_type="int8"`, sets local-only loading, caches the model, and uses
  the `transcribe` task without translation. It does not download models.
  Only `en` and `te` hints are accepted; unknown detection is represented as
  `unknown`.
- `tts_contracts.py`, `tts_agent.py`, and `tts_backends/piper_backend.py`
  provide a provider-neutral synthesis boundary. Piper is lazy-loaded and
  requires configured local `.onnx` and `.onnx.json` voice files. It emits
  validated WAV only, using a bounded writable sink that rejects excess bytes
  during synthesis and closes/discards partial output on failure. The
  configured language-to-voice mapping is server supplied; no language
  catalog, model, or output quality was independently validated. Tenglish
  synthesis intentionally returns `unsupported_language`.
- `voice_pipeline.py` is an internal helper, not a FastAPI route. Callers must
  opt in to TTS. STT/TTS executor timeouts bound the caller's wait; Python
  cannot forcibly stop a native worker thread already running, so the active
  slot remains occupied until that work finishes.
- Optional direct Python dependencies are listed separately in
  `backend/requirements-voice.txt`; they are not added to base requirements
  and were not installed. That file pins versions previously resolved from
  package metadata, not runtime-certified versions. Do not infer Python 3.14
  or Windows compatibility from those pins. Do not configure production voice
  paths until native runtime, model/voice licensing, and consented
  language-quality checks are approved.

### Runtime setup requirements

- Install the optional requirements only in an approved, isolated environment
  after resolving the Windows Code Integrity block through the organization's
  normal IT process. Do not weaken or bypass App Control.
- PyAV, CTranslate2, and ONNX Runtime include native binaries that must be
  permitted by the endpoint policy. The code does not invoke an external
  FFmpeg command-line executable.
- faster-whisper requires a provisioned CTranslate2 model directory containing
  `model.bin` and its accompanying configuration/tokenizer assets. The adapter
  uses CPU INT8 and local-only loading; it does not fetch models.
- Piper requires a locally provisioned `.onnx` voice model and matching
  `.onnx.json` configuration. Review each voice's license independently.
  Neither model nor voice files belong in Git.
- Python 3.14 package resolution/wheel metadata is not native runtime evidence.
  Actual decoder import, faster-whisper inference, Piper synthesis, and
  Telugu/English/Tenglish quality are still acceptance gates.

Example wiring after an approved local model and voices are provisioned:

```python
stt = STTAgent(FasterWhisperBackend(r"<local-model-directory>"))
piper = PiperBackend({
    "english-voice": (r"<english-model.onnx>", r"<english-model.onnx.json>"),
    "telugu-voice": (r"<telugu-model.onnx>", r"<telugu-model.onnx.json>"),
})
tts = TTSAgent(
    piper,
    voice_ids_by_language={"en": "english-voice", "te": "telugu-voice"},
)
pipeline = VoicePipeline(stt_agent=stt, orchestrator=AIOrchestrator(), tts_agent=tts)
result = pipeline.handle_audio(audio_bytes, filename="worker.wav")
```

The placeholders above are not provisioned assets. `synthesize_audio=True`
must be explicitly requested to produce optional WAV output.

## TTS technology comparison

No candidate has been auditioned with representative Telugu, English, or
Tenglish output in this project. Language listings and vendor claims establish
catalog availability, not pronunciation quality or code-switch accuracy.

| Candidate | Telugu and English | Tenglish / code mixing | Python 3.14 and Windows | Resources, privacy, operations, and licensing |
|---|---|---|---|---|
| **Piper (`OHF-Voice/piper1-gpl`)** | The voice catalog lists `te_IN` and English locales. Its commercial-use list includes `te_IN-google-medium` (CC BY-SA 4.0) and `en_US-sam-medium` (CC0); verify the exact model card and training chain for the copies used. | No explicit Tenglish support claim found. Do not assume a single-language voice will switch scripts naturally. | PyPI `piper-tts` 1.9.3 has a `cp39-abi3-win_amd64` wheel and requires Python >=3.9, but its classifiers stop at 3.13. This is wheel evidence, not a 3.14 Windows runtime test. Native binaries remain subject to this machine's App Control policy. | Local/offline ONNX inference; project describes it as fast and local, but no Shramik CPU/RAM benchmark exists. Engine is GPL-3.0-or-later; each voice has separate data/model terms. The project is seeking maintainers, which is an operational risk. Review GPL obligations and voice rights before distribution. |
| **Coqui TTS maintained fork (`idiap/coqui-ai-TTS`)** | A toolkit with many models/languages, but no specific ready-to-deploy Telugu checkpoint has been selected or evaluated here. Language support is model-specific. | No Tenglish guarantee for an unselected checkpoint. | `coqui-tts` 0.29.0 declares Python 3.14 support. Its broader model stack includes PyTorch/audio dependencies; this does not prove that the selected model and full Windows stack run under the current policy. | Can run locally once weights and dependencies are provisioned; model-specific CPU/RAM needs can be substantial. Toolkit code is MPL-2.0; model and dataset licenses are separate. No per-request cloud cost, but hosting and hardware have costs. |
| **Microsoft Edge TTS (`edge-tts`)** | The client can query the service's current voice list. A voice listing alone does not establish language quality. | No reliable mixed-language guarantee or Shramik evaluation. | PyPI 7.4.3 declares Python 3.14 and provides a pure-Python wheel; that covers the client package, not the remote service. | Sends text to Microsoft Edge's online TTS service; it is not an offline engine or the Azure Speech SDK. The library is an unofficial client. PyPI reports `LGPL-3.0-only AND MIT` for the package; that is not a license grant or SLA for the service or voices. Service availability, permitted use, and pricing are not a controlled product contract. |
| **Google Cloud Text-to-Speech** | The official catalog lists Telugu `te-IN-Standard-A/B/C/D` and English voices, including `en-IN` standard and Neural2 voices. | No verified Tenglish behavior. Locale-specific synthesis or SSML does not establish natural code switching. | `google-cloud-texttospeech` 2.38.0 declares Python 3.14 and is a universal wheel; its gRPC dependency must also be resolved and authorized. No runtime test was performed. | Hosted service: text leaves the application and requires billing/network access. Pricing page lists Standard/WaveNet at USD $4 per million characters after the stated free tier, Neural2 at $16 per million after its free tier, and Chirp 3 HD at $30 per million after its free tier; confirm current tier/voice availability and billing region. Service terms and data-processing review are required. |
| **Azure Speech Text to Speech** | The official catalog lists `te-IN-ShrutiNeural` and `te-IN-MohanNeural`, plus English locales and voices. | No verified Telugu-English code-mix behavior for the Telugu voices. | `azure-cognitiveservices-speech` metadata says Python >=3.7 but does not publish Python 3.14 classifiers; 3.14 Windows runtime compatibility is unverified. | Hosted service with a documented free F0 quota and regional pay-as-you-go pricing. Text is sent to Microsoft. Pricing, data residency, and service terms need review. |
| **Indic-Speak (`bodhan-ai/indic-speak`)** | The model card identifies Telugu and English as production languages. | The model card specifically claims continuous code-mixed speech, making it a strong evaluation candidate. This is a publisher claim, not verified Shramik quality. | The example stack uses Transformers, PyTorch, and SNAC. The model card does not establish a working Python 3.14 Windows runtime under this machine's policy. | Local weights are 6.6 GB (plus tokenizer/dependencies); CPU/RAM requirements and latency must be measured on approved deployment hardware. Access is gated. Its Indic Open Model License requires prior written approval for certain third-party hosted inference and has other conditions; legal review is required before serving worker requests. No model was downloaded. |

### Recommendation

1. **Primary baseline for a privacy-first local evaluation: Piper.** It has
   listed Telugu and English voices, runs locally, and avoids sending response
   text to a speech vendor. Confirm engine distribution obligations and the
   exact English/Telugu voice model licenses first. Tenglish is a release
   limitation until evaluated; do not claim that Piper handles it.
2. **Fallback provider candidate: Google Cloud TTS, opt-in only.** Its official
   catalog lists Telugu and English and its client metadata includes Python
   3.14. Enable it only after data-protection approval and an explicit
   product-level choice to send the response text to Google. Do not silently
   fail over from local synthesis to a hosted provider.
3. If natural Tenglish output is mandatory, run a separate licensed
   Indic-Speak evaluation before final engine selection. Obtain model access,
   legal approval for the intended service deployment, and approved compute
   first. Its model card's code-mixing claims and reported metrics are not
   independent verification.

This is a candidate plan, not an engine approval, installation, or quality
claim.

## Provider-neutral TTS design

Keep TTS downstream from text generation and separate from `VoiceAgent`.
Implemented source modules:

- `backend/app/agents/tts_contracts.py`: typed internal synthesis request,
  result, and safe error structures.
- `backend/app/agents/tts_agent.py`: provider-neutral orchestration, limits,
  configured voice selection, output validation, and provider error
  normalization.
- `backend/app/agents/tts_backends/piper_backend.py`: lazy local Piper adapter
  with a bounded output sink. The adapter has only been mock-tested.

Suggested internal request fields:

- Required, bounded, non-whitespace `text`.
- Required language identifier from a server-supported set (`en`, `te`, or
  `tenglish`). A detected language is a hint, not proof of correct synthesis.
- Optional voice key resolved through server configuration; never accept an
  arbitrary executable, filesystem path, or provider voice identifier.
- Output is WAV only in the current implementation; add formats only when an
  approved backend supports and validates them.

Suggested internal result fields:

- `success`, `media_type`, `sample_rate_hz`, `duration_ms`, and a configured
  provider/voice identifier.
- Audio bytes held only in-process; do not put audio bytes in the JSON AI
  contracts, logs, traces, or exception messages.
- A stable error code and safe message on failure. Do not include transcript
  text, credentials, provider response bodies, or personal data in errors.

When a future HTTP layer is approved, return audio as a bounded streaming
response with a correct media type rather than adding base64 audio to
`AIResponse`. Keep existing text responses available if the user did not ask
for audio or synthesis fails.

### Language and voice policy

- Map `te` to an approved Telugu voice and `en` to an approved English voice
  using deployment configuration.
- Preserve the generated text. TTS must not translate, summarize, or rewrite
  it.
- For Tenglish, prefer a model evaluated on Telugu-English mixed text. Do not
  assume sentence splitting and stitching preserves prosody, names, amounts,
  or meaning. If no approved mixed-language voice is available, return text
  without audio or a structured unsupported-language result.
- Do not infer language from a client-supplied voice ID. Do not allow arbitrary
  voice cloning or worker voice samples in this phase.

### Limits, timeouts, and privacy

- Validate text length before synthesis. Bound concurrent jobs, queue depth,
  output bytes, output duration, and total wall time.
- For local native inference, a timed-out Python thread may continue running;
  use a cancellable provider API or an isolated worker process if a hard stop
  is required. Do not promise hard cancellation based only on an async
  timeout wrapper.
- Audio decoding uses a separate process that the parent terminates at its
  configured deadline. Piper's output byte limit is enforced by its writable
  sink during synthesis. Piper's synthesis worker itself is a thread and may
  continue until it finishes after the caller times out.
- Validate the generated container/codec and metadata before returning it.
  Remove any temporary audio on success, error, timeout, and cancellation.
- Keep synthesis local by default. Hosted synthesis requires explicit
  configuration, an approved data-processing path, and a user-visible
  choice where required. No implicit cloud fallback.
- Never log transcripts, generated audio, worker names, grievance details, or
  raw provider payloads. Avoid retaining audio unless a separately approved
  retention policy requires it.

## End-to-end pipeline design

### Audio conversation (internal code present; runtime and route pending)

```text
Authorized audio upload
  -> AudioProcessor [implemented; real PyAV decoding not tested]
  -> STT adapter [implemented; faster-whisper CPU INT8 runtime blocked/unverified]
  -> transcript + language hint
  -> AIOrchestrator.handle_request(worker_message=transcript, ...)
       -> LanguageAgent [implemented]
       -> one selected specialist [implemented]
            ComplaintAgent | WageAgent | SafetyAgent | EvidenceAgent
            | ComplianceAgent | ReportAgent | VoiceAgent
  -> AIResponse.worker_response [implemented text response]
  -> optional TTS adapter [implemented; Piper runtime and voice quality untested]
  -> bounded audio response [internal result only; route/integration pending]
```

The orchestrator calls `ReportAgent` only when report intent is selected; it
does not run every specialist and then always call ReportAgent. The future
audio path should submit the transcript as the existing `worker_message` and
let the current orchestrator perform language/intent analysis. Do not add a
second, conflicting routing path in an audio adapter.

`AudioProcessor` accepts bytes rather than caller-supplied paths, checks
signature and detected container/codec, size, duration, channel count, and
sample rate, applies a parent-enforced process deadline, and closes decoder
resources. Tests verify termination with a stalled fake decoder; real decode,
resampling, and PyAV behavior remain unverified. Audio and transcript values
are not written to logs.

### Document evidence (partially implemented)

```text
Document bytes
  -> DocumentProcessor [implemented, byte input only]
  -> extracted text + processor provenance
  -> server-created EvidenceReference
  -> AIOrchestrator typed evidence_references
  -> EvidenceAgent [implemented]
  -> ReportAgent [separate report intent, trusted server-side analysis only]
```

`DocumentProcessor` extracts embedded searchable-PDF text and uses Tesseract
for scanned PDFs/images when native Tesseract plus `eng` and `tel` data are
available. It does not send raw files to Gemini. Person 4 must authorize
document ownership before constructing the AI request; no public upload route
is provided by Person 3. See [OCR_SETUP.md](./OCR_SETUP.md) for native setup
and real-sample validation steps.

## Existing tests and security review

- The existing suite covers orchestrator routing and context allowlists,
  ignores generic-context evidence references, preserves typed evidence
  references, prevents forged OCR metadata from establishing OCR provenance,
  checks that raw file bytes do not reach Gemini, and redacts agent failures.
- `ReportAgent` still accepts `prior_analyses` from generic context. The
  arbitrary `AIRequest.context` does not prove provenance, and current tests
  exercise passing this field. The contract documentation requires Person 4
  to strip client-supplied analyses and inject only trusted server-side
  results. There is no trusted internal-only field in the current contract;
  do not call client values verified or invent a trust marker. Keep this
  integration boundary open.
- Evidence ownership and worker authorization are route responsibilities.
  The AI layer cannot prove that a supplied evidence reference belongs to the
  authenticated worker.
- OCR tests that invoke Tesseract use mocks. Searchable-PDF extraction uses
  generated in-memory PDFs and is not an OCR-quality test. Native English and
  Telugu OCR remain pending; no accuracy claim is made.
- The [AI backend contract](./AI_BACKEND_CONTRACT.md) already documents the
  request boundary, context minimization, evidence authorization requirement,
  and `prior_analyses` provenance limitation.
- New mocked voice tests cover input validation, decoder/backend failures,
  timeout and concurrency limits, local CPU INT8 options, model caching,
  output validation, language mapping, and that only transcript text crosses
  the orchestrator boundary. They do not measure speech recognition or
  synthesis accuracy.
- PyMuPDF is dual-licensed AGPL-3.0 or commercial; the existing
  [OCR setup](./OCR_SETUP.md) records this. Confirm distribution obligations
  before shipping it.

The voice modules are implementation foundations only. Do not describe the
local engines as runtime-verified or claim Telugu/Tenglish accuracy until
approved native runtime and real, consented evaluation samples are available.

## Validation plan before a TTS release

1. Approve the engine, exact voice checkpoints, license chain, commercial
   distribution terms, and whether any hosted provider may receive response
   text.
2. Establish an approved Windows or deployment-like runtime and verify native
   package imports without relaxing App Control. Do not assume package wheel
   resolution proves runtime compatibility.
3. Keep synthetic or explicitly consented English, Telugu, and Tenglish
   validation text/audio outside Git. Include names, dates, currency amounts,
   acronyms, and representative script switches.
4. Have Telugu/English speakers evaluate intelligibility, pronunciation,
   pacing, and code-switch continuity. Record engine/voice/model version and
   objective measures where applicable. Separate publisher claims from
   locally measured outcomes.
5. Add mocked provider tests for language/voice allowlists, invalid or empty
   text, unsupported format, provider error, timeout, output-size limit,
   cleanup, and ensuring transcript/audio data are absent from logs and
   serialized AI responses.
6. Run a real local synthesis smoke test and inspect the resulting audio
   container before declaring local support. For hosted providers, separately
   test authentication, billing limits, request timeouts, regional behavior,
   and the approved privacy configuration.

No TTS package or model was installed/downloaded and no synthesis quality was
tested for this research.

## Primary sources

- [Piper project](https://github.com/OHF-Voice/piper1-gpl), [voice catalog](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md), [voice licensing](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md), and [commercial-use voice list](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md).
- [Coqui TTS maintained Idiap fork](https://github.com/idiap/coqui-ai-TTS) and [documentation](https://coqui-tts.readthedocs.io/en/latest/).
- [Edge TTS client repository](https://github.com/rany2/edge-tts) and [PyPI package metadata](https://pypi.org/project/edge-tts/).
- [Google Cloud voice catalog](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types), [pricing](https://cloud.google.com/text-to-speech/pricing), and [Python client](https://pypi.org/project/google-cloud-texttospeech/).
- [Azure Speech voice/language support](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts), [pricing](https://azure.microsoft.com/en-us/pricing/details/speech/), and [Python SDK](https://pypi.org/project/azure-cognitiveservices-speech/).
- [Indic-Speak model card](https://huggingface.co/bodhan-ai/indic-speak) and its [Indic Open Model License](https://github.com/Bodhan-AI/bodhan-model-info/blob/main/licenses/indic-open-model-license/v1/Indic_Open_Model_License.md).
