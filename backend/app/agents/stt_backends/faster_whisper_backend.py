from __future__ import annotations

import io
import threading
from pathlib import Path
from typing import Any, Callable

from app.agents.audio_processor import ValidatedAudio
from app.agents.stt_contracts import (
    BackendSegment,
    BackendTranscription,
    STTBackendError,
)


ModelLoader = Callable[..., Any]


class FasterWhisperBackend:
    """Local faster-whisper adapter configured for CPU INT8 inference."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        cpu_threads: int = 4,
        queue_timeout_seconds: float = 0.1,
        model_loader: ModelLoader | None = None,
    ) -> None:
        if cpu_threads < 1:
            raise ValueError("cpu_threads must be positive.")
        if queue_timeout_seconds < 0:
            raise ValueError("queue_timeout_seconds must not be negative.")
        self.model_path = Path(model_path)
        self.cpu_threads = cpu_threads
        self.queue_timeout_seconds = queue_timeout_seconds
        self._model_loader = model_loader
        self._model: Any | None = None
        self._model_lock = threading.Lock()
        self._inference_slot = threading.BoundedSemaphore(1)

    def transcribe(
        self,
        audio: ValidatedAudio,
        *,
        language_hint: str | None = None,
    ) -> BackendTranscription:
        if not self._inference_slot.acquire(timeout=self.queue_timeout_seconds):
            raise STTBackendError(
                "backend_busy",
                "The local speech recognizer is busy.",
            )
        try:
            model = self._get_model()
            options: dict[str, Any] = {
                "task": "transcribe",
                "beam_size": 5,
            }
            if language_hint is not None:
                options["language"] = language_hint
            segments_iter, info = model.transcribe(
                io.BytesIO(audio.audio_bytes),
                **options,
            )
            segments: list[BackendSegment] = []
            text_parts: list[str] = []
            for segment in segments_iter:
                segment_text = str(getattr(segment, "text", "") or "")
                text_parts.append(segment_text)
                start = float(getattr(segment, "start", 0.0))
                end = float(getattr(segment, "end", start))
                segments.append(
                    BackendSegment(
                        start_seconds=max(0.0, start),
                        end_seconds=max(max(0.0, start), end),
                        text=segment_text,
                    )
                )
            detected_language = getattr(info, "language", None)
            probability = getattr(info, "language_probability", None)
            duration = getattr(info, "duration", None)
            return BackendTranscription(
                text="".join(text_parts).strip(),
                detected_language=(
                    str(detected_language) if detected_language is not None else None
                ),
                language_probability=(
                    float(probability) if probability is not None else None
                ),
                segments=tuple(segments),
                duration_seconds=float(duration) if duration is not None else None,
            )
        except STTBackendError:
            raise
        except Exception as exc:
            raise STTBackendError(
                "inference_failed",
                "The local speech recognizer could not process this audio.",
            ) from exc
        finally:
            self._inference_slot.release()

    def _get_model(self) -> Any:
        with self._model_lock:
            if self._model is not None:
                return self._model
            model_file = self.model_path / "model.bin"
            if not self.model_path.is_dir() or not model_file.is_file():
                raise STTBackendError(
                    "model_unavailable",
                    "A provisioned local faster-whisper model was not found.",
                )
            try:
                loader = self._model_loader or self._load_faster_whisper_model
                model = loader(
                    str(self.model_path),
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=self.cpu_threads,
                    local_files_only=True,
                )
            except ImportError as exc:
                raise STTBackendError(
                    "dependency_unavailable",
                    "The optional faster-whisper runtime is unavailable.",
                ) from exc
            except STTBackendError:
                raise
            except Exception as exc:
                raise STTBackendError(
                    "model_unavailable",
                    "The provisioned local faster-whisper model could not be loaded.",
                ) from exc
            self._model = model
            return model

    @staticmethod
    def _load_faster_whisper_model(
        model_path: str,
        **options: Any,
    ) -> Any:
        try:
            from faster_whisper import WhisperModel
        except (ImportError, OSError) as exc:
            raise STTBackendError(
                "dependency_unavailable",
                "The optional faster-whisper runtime is unavailable.",
            ) from exc

        return WhisperModel(model_path, **options)
