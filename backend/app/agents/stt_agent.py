from __future__ import annotations

import logging
import math
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from typing import Protocol

from app.agents.audio_processor import AudioProcessor
from app.agents.stt_contracts import (
    BackendTranscription,
    STTError,
    STTBackendError,
    STTRequest,
    STTResponse,
    TranscriptionSegment,
)

logger = logging.getLogger(__name__)


class STTBackend(Protocol):
    def transcribe(
        self,
        audio: object,
        *,
        language_hint: str | None = None,
    ) -> BackendTranscription: ...


class STTAgent:
    """Validate audio and call an injected provider-neutral STT backend."""

    def __init__(
        self,
        backend: STTBackend,
        *,
        audio_processor: AudioProcessor | None = None,
        backend_timeout_seconds: float = 60,
        queue_timeout_seconds: float = 0.1,
    ) -> None:
        if backend_timeout_seconds <= 0 or queue_timeout_seconds < 0:
            raise ValueError("STT time limits must be positive.")
        self.backend = backend
        self.audio_processor = audio_processor or AudioProcessor()
        self.backend_timeout_seconds = backend_timeout_seconds
        self.queue_timeout_seconds = queue_timeout_seconds
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="shramik-stt",
        )
        self._request_slot = threading.BoundedSemaphore(1)
        self._closed = False

    def transcribe(self, request: STTRequest) -> STTResponse:
        started = time.monotonic()
        if self._closed:
            return self._failure(
                "agent_closed",
                "The speech transcription service is closed.",
                started,
            )
        if not isinstance(request, STTRequest):
            return self._failure(
                "invalid_request",
                "A valid speech transcription request is required.",
                started,
            )
        if request.language_hint not in (None, "en", "te"):
            return self._failure(
                "unsupported_language",
                "Only English and Telugu language hints are supported.",
                started,
            )

        if not self._request_slot.acquire(timeout=self.queue_timeout_seconds):
            return self._failure(
                "backend_busy",
                "The speech transcription service is busy.",
                started,
            )

        release_slot_on_completion = False
        try:
            try:
                processed = self.audio_processor.process_bytes(
                    request.audio_bytes,
                    filename=request.filename,
                    content_type=request.content_type,
                )
            except Exception as exc:
                logger.warning(
                    "Audio validation failed (%s).",
                    type(exc).__name__,
                )
                return self._failure(
                    "audio_validation_failure",
                    "The supplied audio could not be validated.",
                    started,
                )
            if not processed.success or processed.audio is None:
                error = processed.error
                return self._failure(
                    error.code if error is not None else "invalid_audio",
                    error.message if error is not None else "Audio validation failed.",
                    started,
                )

            future: Future[BackendTranscription] = self._executor.submit(
                self.backend.transcribe,
                processed.audio,
                language_hint=request.language_hint,
            )
            try:
                backend_result = future.result(timeout=self.backend_timeout_seconds)
            except TimeoutError:
                future.add_done_callback(self._release_after_timeout)
                release_slot_on_completion = True
                return self._failure(
                    "processing_timeout",
                    "Speech transcription exceeded its time limit.",
                    started,
                )
            return self._success(backend_result, started)
        except STTBackendError as exc:
            code, message = self._safe_backend_error(exc.code)
            return self._failure(code, message, started)
        except Exception as exc:
            logger.warning(
                "Speech transcription backend failed (%s).",
                type(exc).__name__,
            )
            return self._failure(
                "backend_failure",
                "Speech transcription could not be completed.",
                started,
            )
        finally:
            if not release_slot_on_completion:
                self._request_slot.release()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _release_after_timeout(self, future: Future[BackendTranscription]) -> None:
        try:
            future.result()
        except Exception as exc:
            logger.warning(
                "Timed-out speech backend ended with an error (%s).",
                type(exc).__name__,
            )
        finally:
            self._request_slot.release()

    @staticmethod
    def _safe_backend_error(code: str) -> tuple[str, str]:
        safe_messages = {
            "backend_busy": ("backend_busy", "The speech transcription service is busy."),
            "dependency_unavailable": (
                "dependency_unavailable",
                "The optional speech recognition runtime is unavailable.",
            ),
            "model_unavailable": (
                "model_unavailable",
                "The configured local speech recognition model is unavailable.",
            ),
            "inference_failed": (
                "inference_failed",
                "The local speech recognizer could not process this audio.",
            ),
        }
        return safe_messages.get(
            code,
            ("backend_failure", "Speech transcription could not be completed."),
        )

    @staticmethod
    def _success(result: BackendTranscription, started: float) -> STTResponse:
        text = result.text.strip()
        if not text:
            return STTAgent._failure(
                "empty_transcription",
                "No speech was recognized in the supplied audio.",
                started,
            )
        language = result.detected_language
        normalized_language = language.lower() if language else None
        if normalized_language not in {"en", "te"}:
            normalized_language = "unknown"
        probability = result.language_probability
        if probability is not None and (
            not math.isfinite(probability) or not 0 <= probability <= 1
        ):
            probability = None
        segments = []
        for segment in result.segments:
            if not (
                math.isfinite(segment.start_seconds)
                and math.isfinite(segment.end_seconds)
            ):
                continue
            start = max(0.0, segment.start_seconds)
            end = max(start, segment.end_seconds)
            segments.append(
                TranscriptionSegment(
                    start_seconds=start,
                    end_seconds=end,
                    text=segment.text,
                )
            )
        duration = result.duration_seconds
        if duration is not None and not math.isfinite(duration):
            duration = None
        return STTResponse(
            success=True,
            transcription=text,
            detected_language=normalized_language,
            language_probability=probability,
            segments=segments,
            duration_seconds=(
                max(0.0, duration)
                if duration is not None
                else None
            ),
            processing_time_ms=STTAgent._elapsed_ms(started),
        )

    @staticmethod
    def _failure(code: str, message: str, started: float) -> STTResponse:
        return STTResponse(
            success=False,
            processing_time_ms=STTAgent._elapsed_ms(started),
            error=STTError(code=code, message=message),
        )

    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return max(0, int((time.monotonic() - started) * 1000))
