from __future__ import annotations

import io
import logging
import threading
import time
import wave
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from typing import Any, Protocol

from app.agents.tts_contracts import (
    BackendSynthesis,
    TTSBackendError,
    TTSError,
    TTSRequest,
    TTSResponse,
    TTSSynthesisResult,
)

logger = logging.getLogger(__name__)


class TTSBackend(Protocol):
    def synthesize(
        self,
        text: str,
        *,
        language: str,
        voice_id: str,
        output_format: str,
        max_output_size_bytes: int,
    ) -> BackendSynthesis: ...


class TTSAgent:
    """Provider-neutral speech synthesis with bounded, validated WAV output."""

    def __init__(
        self,
        backend: TTSBackend | None,
        *,
        voice_ids_by_language: dict[str, str] | None = None,
        max_text_length: int = 5_000,
        max_output_size_bytes: int = 10 * 1024 * 1024,
        max_output_duration_seconds: float = 120,
        synthesis_timeout_seconds: float = 30,
        queue_timeout_seconds: float = 0.1,
    ) -> None:
        if min(
            max_text_length,
            max_output_size_bytes,
            max_output_duration_seconds,
            synthesis_timeout_seconds,
        ) <= 0 or queue_timeout_seconds < 0:
            raise ValueError("TTS limits must be positive.")
        self.backend = backend
        self.voice_ids_by_language = dict(voice_ids_by_language or {})
        self.max_text_length = max_text_length
        self.max_output_size_bytes = max_output_size_bytes
        self.max_output_duration_seconds = float(max_output_duration_seconds)
        self.synthesis_timeout_seconds = float(synthesis_timeout_seconds)
        self.queue_timeout_seconds = queue_timeout_seconds
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="shramik-tts",
        )
        self._request_slot = threading.BoundedSemaphore(1)
        self._closed = False

    def synthesize(self, request: TTSRequest) -> TTSSynthesisResult:
        started = time.monotonic()
        if self._closed:
            return self._failure(
                "agent_closed",
                "The speech synthesis service is closed.",
                started,
            )
        if not isinstance(request, TTSRequest):
            return self._failure(
                "invalid_request",
                "A valid speech synthesis request is required.",
                started,
            )
        if not isinstance(request.text, str) or not isinstance(request.language, str):
            return self._failure(
                "invalid_request",
                "Speech text and language must be strings.",
                started,
            )
        if not request.text.strip():
            return self._failure("empty_text", "Text to synthesize is required.", started)
        if len(request.text) > self.max_text_length:
            return self._failure(
                "text_length_limit_exceeded",
                "Text exceeds the configured synthesis limit.",
                started,
            )
        if request.language == "tenglish":
            return self._failure(
                "unsupported_language",
                "Tenglish synthesis is not available until a mixed-language voice is evaluated.",
                started,
            )
        if request.language not in {"en", "te"}:
            return self._failure(
                "unsupported_language",
                "The requested synthesis language is not supported.",
                started,
            )
        if self.backend is None:
            return self._failure(
                "engine_unavailable",
                "No speech synthesis engine is configured.",
                started,
            )
        voice_id = self.voice_ids_by_language.get(request.language)
        if not voice_id:
            return self._failure(
                "voice_unavailable",
                "No approved voice is configured for the requested language.",
                started,
            )
        if not self._request_slot.acquire(timeout=self.queue_timeout_seconds):
            return self._failure(
                "backend_busy",
                "The speech synthesis service is busy.",
                started,
            )

        release_slot_on_completion = False
        try:
            future: Future[BackendSynthesis] = self._executor.submit(
                self.backend.synthesize,
                request.text,
                language=request.language,
                voice_id=voice_id,
                output_format="wav",
                max_output_size_bytes=self.max_output_size_bytes,
            )
            try:
                output = future.result(timeout=self.synthesis_timeout_seconds)
            except TimeoutError:
                future.add_done_callback(self._release_after_timeout)
                release_slot_on_completion = True
                return self._failure(
                    "synthesis_timeout",
                    "Speech synthesis exceeded its time limit.",
                    started,
                )
            return self._validate_output(output, voice_id, started)
        except TTSBackendError as exc:
            code, message = self._safe_backend_error(exc.code)
            return self._failure(code, message, started)
        except Exception as exc:
            logger.warning("Speech synthesis backend failed (%s).", type(exc).__name__)
            return self._failure(
                "synthesis_failed",
                "Speech synthesis could not be completed.",
                started,
            )
        finally:
            if not release_slot_on_completion:
                self._request_slot.release()

    def synthesize_response(
        self,
        response: Any,
    ) -> TTSSynthesisResult:
        """Synthesize the existing text response without changing AI contracts."""
        if self._response_value(response, "success") is not True:
            return self._failure(
                "response_unavailable",
                "Only a successful AI response can be synthesized.",
                time.monotonic(),
            )
        worker_response = self._response_value(response, "worker_response")
        detected_language = self._response_value(response, "detected_language")
        if not isinstance(worker_response, str):
            return self._failure(
                "response_unavailable",
                "The AI response does not contain text for speech synthesis.",
                time.monotonic(),
            )
        language = self._normalize_language(detected_language)
        if language is None:
            return self._failure(
                "unsupported_language",
                "The AI response language is not supported for speech synthesis.",
                time.monotonic(),
            )
        return self.synthesize(TTSRequest(text=worker_response, language=language))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _release_after_timeout(self, future: Future[BackendSynthesis]) -> None:
        try:
            future.result()
        except Exception as exc:
            logger.warning(
                "Timed-out speech synthesis ended with an error (%s).",
                type(exc).__name__,
            )
        finally:
            self._request_slot.release()

    @staticmethod
    def _safe_backend_error(code: str) -> tuple[str, str]:
        safe_messages = {
            "dependency_unavailable": (
                "dependency_unavailable",
                "The optional local speech synthesis runtime is unavailable.",
            ),
            "voice_unavailable": (
                "voice_unavailable",
                "The configured local speech voice is unavailable.",
            ),
            "unsupported_format": (
                "unsupported_format",
                "The requested speech output format is unsupported.",
            ),
            "unsupported_language": (
                "unsupported_language",
                "The configured local speech voice does not support this language.",
            ),
            "invalid_audio_output": (
                "invalid_audio_output",
                "The speech engine returned invalid audio.",
            ),
            "output_size_limit_exceeded": (
                "output_size_limit_exceeded",
                "Generated audio exceeds the configured output-size limit.",
            ),
        }
        return safe_messages.get(
            code,
            ("synthesis_failed", "Speech synthesis could not be completed."),
        )

    def _validate_output(
        self,
        output: BackendSynthesis,
        voice_id: str,
        started: float,
    ) -> TTSSynthesisResult:
        audio_bytes = output.audio_bytes
        if not isinstance(audio_bytes, bytes) or not audio_bytes:
            return self._failure(
                "invalid_audio_output",
                "The speech engine returned no audio data.",
                started,
            )
        if len(audio_bytes) > self.max_output_size_bytes:
            return self._failure(
                "output_size_limit_exceeded",
                "Generated audio exceeds the configured output-size limit.",
                started,
            )
        if (
            output.format.lower() != "wav"
            or output.media_type.lower() not in {"audio/wav", "audio/x-wav"}
            or not (audio_bytes.startswith(b"RIFF") and audio_bytes[8:12] == b"WAVE")
        ):
            return self._failure(
                "invalid_audio_output",
                "The speech engine returned an unsupported audio container.",
                started,
            )
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
                sample_rate = wav_file.getframerate()
                channels = wav_file.getnchannels()
                frames = wav_file.getnframes()
                duration_seconds = frames / sample_rate
        except (wave.Error, EOFError, ZeroDivisionError):
            return self._failure(
                "invalid_audio_output",
                "The speech engine returned a corrupt WAV file.",
                started,
            )
        if (
            sample_rate < 8_000
            or sample_rate > 48_000
            or channels < 1
            or channels > 2
            or duration_seconds <= 0
        ):
            return self._failure(
                "invalid_audio_output",
                "Generated audio metadata is outside the supported range.",
                started,
            )
        if duration_seconds > self.max_output_duration_seconds:
            return self._failure(
                "output_duration_limit_exceeded",
                "Generated audio exceeds the configured duration limit.",
                started,
            )
        return TTSSynthesisResult(
            response=TTSResponse(
                success=True,
                media_type="audio/wav",
                format="wav",
                duration_ms=int(duration_seconds * 1_000),
                sample_rate_hz=sample_rate,
                channels=channels,
                voice_id=voice_id,
                processing_time_ms=self._elapsed_ms(started),
            ),
            audio_bytes=audio_bytes,
        )

    @staticmethod
    def _response_value(response: Any, key: str) -> Any:
        if isinstance(response, dict):
            return response.get(key)
        return getattr(response, key, None)

    @staticmethod
    def _normalize_language(language: Any) -> str | None:
        if not isinstance(language, str):
            return None
        normalized = language.strip().lower()
        if normalized in {"en", "english"}:
            return "en"
        if normalized in {"te", "telugu"}:
            return "te"
        if normalized in {"tenglish", "te-en", "te-en-in"}:
            return "tenglish"
        return None

    @staticmethod
    def _failure(code: str, message: str, started: float) -> TTSSynthesisResult:
        return TTSSynthesisResult(
            response=TTSResponse(
                success=False,
                processing_time_ms=TTSAgent._elapsed_ms(started),
                error=TTSError(code=code, message=message),
            )
        )

    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return max(0, int((time.monotonic() - started) * 1_000))
