from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from app.agents.stt_agent import STTAgent
from app.agents.stt_contracts import LanguageHint, STTRequest, STTResponse
from app.agents.tts_agent import TTSAgent
from app.agents.tts_contracts import TTSSynthesisResult

logger = logging.getLogger(__name__)


class RequestOrchestrator(Protocol):
    def handle_request(self, request: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True, repr=False)
class VoicePipelineResult:
    success: bool
    transcription: STTResponse
    ai_response: dict[str, Any] | None = None
    speech: TTSSynthesisResult | None = None
    error: dict[str, str] | None = None

    def __repr__(self) -> str:
        return (
            "VoicePipelineResult("
            f"success={self.success}, "
            f"transcription_success={self.transcription.success}, "
            f"has_ai_response={self.ai_response is not None}, "
            f"has_speech={self.speech is not None})"
        )


class VoicePipeline:
    """Connect audio input to the existing text orchestrator without routes."""

    def __init__(
        self,
        *,
        stt_agent: STTAgent,
        orchestrator: RequestOrchestrator,
        tts_agent: TTSAgent | None = None,
    ) -> None:
        self.stt_agent = stt_agent
        self.orchestrator = orchestrator
        self.tts_agent = tts_agent or TTSAgent(backend=None)

    def handle_audio(
        self,
        audio_bytes: bytes,
        *,
        filename: str,
        content_type: str | None = None,
        language_hint: LanguageHint | None = None,
        synthesize_audio: bool = False,
    ) -> VoicePipelineResult:
        transcription = self.stt_agent.transcribe(
            STTRequest(
                audio_bytes=audio_bytes,
                filename=filename,
                content_type=content_type,
                language_hint=language_hint,
            )
        )
        if not transcription.success or transcription.transcription is None:
            error = transcription.error
            return VoicePipelineResult(
                success=False,
                transcription=transcription,
                error={
                    "code": error.code if error is not None else "stt_failure",
                    "message": (
                        error.message
                        if error is not None
                        else "Speech transcription failed."
                    ),
                },
            )

        try:
            # Only recognized text crosses the AI boundary; audio bytes remain
            # within the speech input adapter.
            ai_response = self.orchestrator.handle_request(
                {"worker_message": transcription.transcription}
            )
        except Exception as exc:
            logger.warning(
                "Voice pipeline orchestration failed (%s).",
                type(exc).__name__,
            )
            return VoicePipelineResult(
                success=False,
                transcription=transcription,
                error={
                    "code": "orchestrator_failure",
                    "message": "The worker request could not be processed.",
                },
            )

        if not isinstance(ai_response, dict):
            return VoicePipelineResult(
                success=False,
                transcription=transcription,
                error={
                    "code": "invalid_orchestrator_response",
                    "message": "The AI orchestrator returned an invalid response.",
                },
            )
        if not ai_response.get("success"):
            error_value = ai_response.get("error")
            error = error_value if isinstance(error_value, dict) else {}
            return VoicePipelineResult(
                success=False,
                transcription=transcription,
                ai_response=ai_response,
                error={
                    "code": str(error.get("code", "orchestrator_failure")),
                    "message": str(
                        error.get("message", "The worker request could not be processed.")
                    ),
                },
            )

        speech = (
            self.tts_agent.synthesize_response(ai_response)
            if synthesize_audio
            else None
        )
        return VoicePipelineResult(
            success=True,
            transcription=transcription,
            ai_response=ai_response,
            speech=speech,
        )
