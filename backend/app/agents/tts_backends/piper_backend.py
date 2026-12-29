from __future__ import annotations

import io
import threading
import wave
from pathlib import Path
from typing import Any

from app.agents.tts_contracts import BackendSynthesis, TTSBackendError


class _OutputSizeExceeded(Exception):
    pass


class _BoundedAudioSink(io.BytesIO):
    def __init__(self, max_size_bytes: int) -> None:
        if max_size_bytes <= 0:
            raise ValueError("max_size_bytes must be positive.")
        super().__init__()
        self._max_size_bytes = max_size_bytes

    def write(self, data: bytes | bytearray | memoryview) -> int:
        if self.tell() + memoryview(data).nbytes > self._max_size_bytes:
            raise _OutputSizeExceeded
        return super().write(data)

    def truncate(self, size: int | None = None) -> int:
        target_size = self.tell() if size is None else size
        if target_size > self._max_size_bytes:
            raise _OutputSizeExceeded
        return super().truncate(size)


class PiperBackend:
    """Optional offline Piper adapter; voice files must be provisioned locally."""

    def __init__(self, voices: dict[str, tuple[str | Path, str | Path]]) -> None:
        self._voice_files = {
            voice_id: (Path(model_path), Path(config_path))
            for voice_id, (model_path, config_path) in voices.items()
        }
        self._voices: dict[str, Any] = {}
        self._lock = threading.Lock()

    def synthesize(
        self,
        text: str,
        *,
        language: str,
        voice_id: str,
        output_format: str,
        max_output_size_bytes: int,
    ) -> BackendSynthesis:
        if output_format != "wav":
            raise TTSBackendError(
                "unsupported_format",
                "The local Piper adapter supports WAV output only.",
            )
        if language not in {"en", "te"}:
            raise TTSBackendError(
                "unsupported_language",
                "The configured Piper adapter has no evaluated mixed-language voice.",
            )
        voice = self._get_voice(voice_id)
        output = _BoundedAudioSink(max_output_size_bytes)
        try:
            with wave.open(output, "wb") as wav_file:
                voice.synthesize_wav(text, wav_file)
            audio_bytes = output.getvalue()
        except _OutputSizeExceeded as exc:
            raise TTSBackendError(
                "output_size_limit_exceeded",
                "Generated audio exceeds the configured output-size limit.",
            ) from exc
        finally:
            output.close()
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
                sample_rate = wav_file.getframerate()
                channels = wav_file.getnchannels()
                duration = wav_file.getnframes() / sample_rate
        except (wave.Error, EOFError) as exc:
            raise TTSBackendError(
                "invalid_audio_output",
                "The local TTS engine produced an invalid audio container.",
            ) from exc
        return BackendSynthesis(
            audio_bytes=audio_bytes,
            media_type="audio/wav",
            format="wav",
            duration_seconds=duration,
            sample_rate_hz=sample_rate,
            channels=channels,
        )

    def _get_voice(self, voice_id: str) -> Any:
        with self._lock:
            if voice_id in self._voices:
                return self._voices[voice_id]
            configured_files = self._voice_files.get(voice_id)
            if configured_files is None:
                raise TTSBackendError(
                    "voice_unavailable",
                    "No local voice is configured for the requested language.",
                )
            model_path, config_path = configured_files
            if not model_path.is_file() or not config_path.is_file():
                raise TTSBackendError(
                    "voice_unavailable",
                    "A provisioned local Piper voice was not found.",
                )
            try:
                from piper import PiperVoice
            except (ImportError, OSError) as exc:
                raise TTSBackendError(
                    "dependency_unavailable",
                    "The optional Piper runtime is unavailable.",
                ) from exc
            try:
                voice = PiperVoice.load(
                    str(model_path),
                    config_path=str(config_path),
                    use_cuda=False,
                )
            except Exception as exc:
                raise TTSBackendError(
                    "voice_unavailable",
                    "The provisioned local Piper voice could not be loaded.",
                ) from exc
            self._voices[voice_id] = voice
            return voice
