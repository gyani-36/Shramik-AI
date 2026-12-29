from __future__ import annotations

import io
import math
import multiprocessing
from multiprocessing import shared_memory
import time
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Any, BinaryIO, Callable


_SUPPORTED_FILES = {
    ".wav": (
        "wav",
        {"audio/wav", "audio/x-wav", "audio/wave"},
        {"wav"},
        {"pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le", "pcm_u8"},
    ),
    ".mp3": (
        "mp3",
        {"audio/mpeg", "audio/mp3"},
        {"mp3"},
        {"mp3", "mp3float"},
    ),
    ".flac": (
        "flac",
        {"audio/flac", "audio/x-flac"},
        {"flac"},
        {"flac"},
    ),
    ".ogg": (
        "ogg",
        {"audio/ogg", "application/ogg"},
        {"ogg"},
        {"opus", "vorbis", "flac"},
    ),
    ".opus": (
        "opus",
        {"audio/opus", "audio/ogg", "application/ogg"},
        {"ogg"},
        {"opus"},
    ),
    ".webm": (
        "webm",
        {"audio/webm", "video/webm"},
        {"webm", "matroska"},
        {"opus", "vorbis"},
    ),
    ".m4a": (
        "m4a",
        {"audio/mp4", "audio/x-m4a", "audio/m4a"},
        {"mp4", "m4a", "mov"},
        {"aac", "alac"},
    ),
    ".mp4": (
        "mp4",
        {"audio/mp4", "video/mp4"},
        {"mp4", "mov"},
        {"aac", "alac"},
    ),
}


@dataclass(frozen=True, repr=False)
class ValidatedAudio:
    audio_bytes: bytes = field(repr=False)
    source_file_type: str
    codec: str
    channels: int
    sample_rate_hz: int
    duration_seconds: float

    def __repr__(self) -> str:
        return (
            "ValidatedAudio("
            f"source_file_type={self.source_file_type!r}, "
            f"codec={self.codec!r}, "
            f"duration_seconds={self.duration_seconds:.3f}, "
            f"size_bytes={len(self.audio_bytes)})"
        )


@dataclass(frozen=True)
class AudioProcessingError:
    code: str
    message: str


@dataclass(frozen=True)
class AudioProcessingResult:
    success: bool
    audio: ValidatedAudio | None = None
    error: AudioProcessingError | None = None


class _AudioFailure(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


ContainerOpener = Callable[[BinaryIO, float], Any]
ProcessFactory = Callable[..., Any]


class AudioProcessor:
    """Validate in-memory audio without accepting or opening caller paths."""

    def __init__(
        self,
        *,
        max_file_size_bytes: int = 25 * 1024 * 1024,
        max_duration_seconds: float = 90,
        max_channels: int = 2,
        min_sample_rate_hz: int = 8_000,
        max_sample_rate_hz: int = 48_000,
        decode_timeout_seconds: float = 15,
        container_opener: ContainerOpener | None = None,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        if min(
            max_file_size_bytes,
            max_duration_seconds,
            max_channels,
            min_sample_rate_hz,
            max_sample_rate_hz,
            decode_timeout_seconds,
        ) <= 0:
            raise ValueError("Audio processing limits must be positive.")
        if min_sample_rate_hz > max_sample_rate_hz:
            raise ValueError("Minimum sample rate must not exceed maximum.")

        self.max_file_size_bytes = max_file_size_bytes
        self.max_duration_seconds = float(max_duration_seconds)
        self.max_channels = max_channels
        self.min_sample_rate_hz = min_sample_rate_hz
        self.max_sample_rate_hz = max_sample_rate_hz
        self.decode_timeout_seconds = float(decode_timeout_seconds)
        self._container_opener = container_opener
        self._process_context = multiprocessing.get_context("spawn")
        self._process_factory = process_factory or self._process_context.Process

    def process_bytes(
        self,
        data: bytes | bytearray | memoryview,
        *,
        filename: str,
        content_type: str | None = None,
    ) -> AudioProcessingResult:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return self._failure(
                "invalid_input",
                "Audio content must be supplied as bytes.",
            )
        if (
            not isinstance(filename, str)
            or not filename.strip()
            or "/" in filename
            or "\\" in filename
            or "\x00" in filename
        ):
            return self._failure(
                "invalid_filename",
                "A file name without a path is required.",
            )

        input_size = data.nbytes if isinstance(data, memoryview) else len(data)
        if input_size == 0:
            return self._failure("empty_audio", "The supplied audio is empty.")
        if input_size > self.max_file_size_bytes:
            return self._failure(
                "file_size_limit_exceeded",
                "Audio exceeds the configured file-size limit.",
            )

        extension = PurePath(filename).suffix.lower()
        file_config = _SUPPORTED_FILES.get(extension)
        if file_config is None:
            return self._failure(
                "unsupported_format",
                "The audio format is not supported.",
            )
        source_type, allowed_mime_types, allowed_containers, allowed_codecs = (
            file_config
        )
        if content_type is not None:
            if not isinstance(content_type, str):
                return self._failure(
                    "invalid_content_type",
                    "The audio content type must be a string.",
                )
            normalized_content_type = content_type.split(";", 1)[0].strip().lower()
            if normalized_content_type not in allowed_mime_types:
                return self._failure(
                    "content_type_mismatch",
                    "The file extension and audio content type do not match.",
                )

        audio_bytes = data if isinstance(data, bytes) else bytes(data)
        if not self._has_expected_signature(audio_bytes, extension):
            return self._failure(
                "invalid_signature",
                "The file signature does not match a supported audio format.",
            )

        return self._decode_isolated(
            audio_bytes,
            source_type=source_type,
            allowed_containers=allowed_containers,
            allowed_codecs=allowed_codecs,
        )

    def _decode_isolated(
        self,
        audio_bytes: bytes,
        *,
        source_type: str,
        allowed_containers: set[str],
        allowed_codecs: set[str],
    ) -> AudioProcessingResult:
        deadline = time.monotonic() + self.decode_timeout_seconds
        receive_connection = None
        send_connection = None
        process = None
        process_started = False
        timed_out = False
        cleanup_failed = False
        payload: Any = None
        worker_error: str | None = None
        shared_audio = None
        settings = {
            "max_file_size_bytes": self.max_file_size_bytes,
            "max_duration_seconds": self.max_duration_seconds,
            "max_channels": self.max_channels,
            "min_sample_rate_hz": self.min_sample_rate_hz,
            "max_sample_rate_hz": self.max_sample_rate_hz,
            "decode_timeout_seconds": self.decode_timeout_seconds,
        }

        try:
            shared_audio = shared_memory.SharedMemory(
                create=True,
                size=len(audio_bytes),
            )
            shared_audio.buf[: len(audio_bytes)] = audio_bytes
            receive_connection, send_connection = self._process_context.Pipe(
                duplex=False
            )
            process = self._process_factory(
                target=_audio_decode_worker,
                args=(
                    send_connection,
                    shared_audio.name,
                    len(audio_bytes),
                    source_type,
                    allowed_containers,
                    allowed_codecs,
                    settings,
                    self._container_opener,
                ),
                daemon=True,
            )
            process.start()
            process_started = True
            send_connection.close()
            remaining = max(0.0, deadline - time.monotonic())
            if not receive_connection.poll(remaining):
                timed_out = True
            else:
                try:
                    payload = receive_connection.recv()
                except EOFError:
                    worker_error = "decoder_worker_failed"
                else:
                    remaining = max(0.0, deadline - time.monotonic())
                    process.join(timeout=remaining)
                    if process.is_alive():
                        timed_out = True
        except Exception:
            worker_error = (
                "decoder_worker_failed"
                if process_started
                else "decoder_worker_unavailable"
            )
        finally:
            if receive_connection is not None:
                receive_connection.close()
            if send_connection is not None:
                send_connection.close()
            if process is not None:
                if process_started and process.is_alive():
                    cleanup_failed = not self._terminate_process(process)
                if process_started and not process.is_alive():
                    process.join()
                if not process_started or not process.is_alive():
                    process.close()
            if shared_audio is not None:
                try:
                    shared_audio.close()
                except FileNotFoundError:
                    pass
                except OSError:
                    cleanup_failed = True
                try:
                    shared_audio.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    cleanup_failed = True

        if cleanup_failed:
            return self._failure(
                "worker_cleanup_failed",
                "The audio decoder worker could not be stopped cleanly.",
            )
        if timed_out:
            return self._failure(
                "processing_timeout",
                "Audio validation exceeded its time limit.",
            )
        if worker_error is not None:
            return self._failure(
                worker_error,
                "The isolated audio decoder could not complete validation.",
            )
        if not isinstance(payload, dict):
            return self._failure(
                "decoder_worker_failed",
                "The isolated audio decoder returned an invalid result.",
            )
        if payload.get("success") is not True:
            error = payload.get("error")
            if isinstance(error, dict):
                return self._failure(
                    str(error.get("code", "corrupt_audio")),
                    str(error.get("message", "Audio validation failed.")),
                )
            return self._failure(
                "decoder_worker_failed",
                "The isolated audio decoder returned an invalid error.",
            )

        metadata = payload.get("audio")
        if not isinstance(metadata, dict):
            return self._failure(
                "decoder_worker_failed",
                "The isolated audio decoder returned invalid metadata.",
            )
        try:
            return AudioProcessingResult(
                success=True,
                audio=ValidatedAudio(
                    audio_bytes=audio_bytes,
                    source_file_type=str(metadata["source_file_type"]),
                    codec=str(metadata["codec"]),
                    channels=int(metadata["channels"]),
                    sample_rate_hz=int(metadata["sample_rate_hz"]),
                    duration_seconds=float(metadata["duration_seconds"]),
                ),
            )
        except (KeyError, TypeError, ValueError):
            return self._failure(
                "decoder_worker_failed",
                "The isolated audio decoder returned invalid metadata.",
            )

    @staticmethod
    def _terminate_process(process: Any) -> bool:
        try:
            process.terminate()
        except (OSError, ValueError):
            pass
        process.join(timeout=0.25)
        if process.is_alive():
            try:
                process.kill()
            except (OSError, ValueError):
                if process.is_alive():
                    return False
            process.join(timeout=1)
        return not process.is_alive()

    def _decode_in_current_process(
        self,
        audio_bytes: bytes,
        *,
        source_type: str,
        allowed_containers: set[str],
        allowed_codecs: set[str],
    ) -> AudioProcessingResult:
        try:
            container = self._open_container(audio_bytes)
        except _AudioFailure as failure:
            return self._failure(failure.code, failure.message)
        except ImportError:
            return self._failure(
                "dependency_unavailable",
                "PyAV is required to validate and decode audio.",
            )
        except TimeoutError:
            return self._failure(
                "processing_timeout",
                "Audio validation exceeded its time limit.",
            )
        except Exception:
            return self._failure(
                "corrupt_audio",
                "The audio container could not be opened.",
            )

        result: AudioProcessingResult | None = None
        cleanup_failed = False
        try:
            result = self._validate_container(
                container,
                audio_bytes=audio_bytes,
                source_type=source_type,
                allowed_containers=allowed_containers,
                allowed_codecs=allowed_codecs,
            )
        finally:
            close = getattr(container, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    cleanup_failed = True

        if cleanup_failed:
            return self._failure(
                "cleanup_failed",
                "Audio validation could not release its decoder resources.",
            )
        if result is None:
            return self._failure(
                "corrupt_audio",
                "The audio stream could not be safely validated.",
            )
        return result

    def _validate_container(
        self,
        container: Any,
        *,
        audio_bytes: bytes,
        source_type: str,
        allowed_containers: set[str],
        allowed_codecs: set[str],
    ) -> AudioProcessingResult:
        try:
            format_name = getattr(getattr(container, "format", None), "name", "")
            format_aliases = {
                part.strip().lower() for part in str(format_name).split(",")
            }
            if not format_aliases.intersection(allowed_containers):
                raise _AudioFailure(
                    "unsupported_format",
                    "The detected audio container is not supported.",
                )

            audio_streams = getattr(
                getattr(container, "streams", None),
                "audio",
                (),
            )
            if not audio_streams:
                raise _AudioFailure(
                    "invalid_audio",
                    "The container does not contain an audio stream.",
                )
            stream = audio_streams[0]
            codec_context = getattr(stream, "codec_context", None)
            codec_name = str(getattr(codec_context, "name", "") or "").lower()
            if codec_name not in allowed_codecs:
                raise _AudioFailure(
                    "unsupported_codec",
                    "The detected audio codec is not supported.",
                )

            channels = self._channels(codec_context)
            sample_rate = self._sample_rate(codec_context)
            if channels < 1 or channels > self.max_channels:
                raise _AudioFailure(
                    "channel_limit_exceeded",
                    "Audio channel count is outside the supported range.",
                )
            if not self._valid_sample_rate(sample_rate):
                raise _AudioFailure(
                    "sample_rate_unsupported",
                    "Audio sample rate is outside the supported range.",
                )

            declared_duration = getattr(container, "duration", None)
            if declared_duration is not None:
                duration = float(declared_duration) / 1_000_000
                if not math.isfinite(duration) or duration < 0:
                    raise _AudioFailure(
                        "invalid_audio",
                        "The audio container reports an invalid duration.",
                    )
                if duration > self.max_duration_seconds:
                    raise _AudioFailure(
                        "duration_limit_exceeded",
                        "Audio exceeds the configured duration limit.",
                    )

            deadline = time.monotonic() + self.decode_timeout_seconds
            decoded_duration = 0.0
            frame_count = 0
            try:
                frames = container.decode(audio=stream.index)
                for frame in frames:
                    if time.monotonic() > deadline:
                        raise _AudioFailure(
                            "processing_timeout",
                            "Audio validation exceeded its time limit.",
                        )
                    frame_sample_rate = int(
                        getattr(frame, "sample_rate", 0) or sample_rate
                    )
                    frame_samples = int(getattr(frame, "samples", 0) or 0)
                    if frame_samples <= 0 or not self._valid_sample_rate(
                        frame_sample_rate
                    ):
                        raise _AudioFailure(
                            "invalid_audio",
                            "The audio stream contains an invalid frame.",
                        )
                    decoded_duration += frame_samples / frame_sample_rate
                    frame_count += 1
                    if decoded_duration > self.max_duration_seconds:
                        raise _AudioFailure(
                            "duration_limit_exceeded",
                            "Audio exceeds the configured duration limit.",
                        )
            except _AudioFailure:
                raise
            except TimeoutError as exc:
                raise _AudioFailure(
                    "processing_timeout",
                    "Audio validation exceeded its time limit.",
                ) from exc
            except Exception as exc:
                raise _AudioFailure(
                    "corrupt_audio",
                    "The audio stream could not be decoded.",
                ) from exc

            if frame_count == 0 or decoded_duration <= 0:
                raise _AudioFailure(
                    "empty_audio",
                    "The audio stream contains no decodable samples.",
                )

            return AudioProcessingResult(
                success=True,
                audio=ValidatedAudio(
                    audio_bytes=audio_bytes,
                    source_file_type=source_type,
                    codec=codec_name,
                    channels=channels,
                    sample_rate_hz=sample_rate,
                    duration_seconds=decoded_duration,
                ),
            )
        except _AudioFailure as failure:
            return self._failure(failure.code, failure.message)
        except Exception:
            return self._failure(
                "corrupt_audio",
                "The audio stream could not be safely validated.",
            )

    def _open_container(self, audio_bytes: bytes) -> Any:
        if self._container_opener is not None:
            return self._container_opener(
                io.BytesIO(audio_bytes),
                self.decode_timeout_seconds,
            )
        try:
            import av
        except (ImportError, OSError) as exc:
            raise _AudioFailure(
                "dependency_unavailable",
                "PyAV is required to validate and decode audio.",
            ) from exc

        return av.open(
            io.BytesIO(audio_bytes),
            mode="r",
            timeout=(self.decode_timeout_seconds, self.decode_timeout_seconds),
        )

    @staticmethod
    def _has_expected_signature(data: bytes, extension: str) -> bool:
        if extension == ".wav":
            return data.startswith(b"RIFF") and data[8:12] == b"WAVE"
        if extension == ".mp3":
            return data.startswith(b"ID3") or (
                len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0
            )
        if extension == ".flac":
            return data.startswith(b"fLaC")
        if extension in {".ogg", ".opus"}:
            return data.startswith(b"OggS")
        if extension == ".webm":
            return data.startswith(b"\x1a\x45\xdf\xa3")
        if extension in {".m4a", ".mp4"}:
            return len(data) >= 12 and data[4:8] == b"ftyp"
        return False

    @staticmethod
    def _channels(codec_context: Any) -> int:
        channels = getattr(codec_context, "channels", None)
        if channels is not None:
            return int(channels)
        layout = getattr(codec_context, "layout", None)
        return int(getattr(layout, "nb_channels", 0) or 0)

    @staticmethod
    def _sample_rate(codec_context: Any) -> int:
        return int(getattr(codec_context, "sample_rate", 0) or 0)

    def _valid_sample_rate(self, sample_rate: int) -> bool:
        return self.min_sample_rate_hz <= sample_rate <= self.max_sample_rate_hz

    @staticmethod
    def _failure(code: str, message: str) -> AudioProcessingResult:
        return AudioProcessingResult(
            success=False,
            error=AudioProcessingError(code=code, message=message),
        )


def _audio_decode_worker(
    send_connection: Any,
    shared_memory_name: str,
    audio_size_bytes: int,
    source_type: str,
    allowed_containers: set[str],
    allowed_codecs: set[str],
    settings: dict[str, Any],
    container_opener: ContainerOpener | None,
) -> None:
    payload: dict[str, Any]
    try:
        shared_audio = shared_memory.SharedMemory(name=shared_memory_name)
        try:
            audio_bytes = bytes(shared_audio.buf[:audio_size_bytes])
        finally:
            shared_audio.close()
        processor = AudioProcessor(
            **settings,
            container_opener=container_opener,
        )
        result = processor._decode_in_current_process(
            audio_bytes,
            source_type=source_type,
            allowed_containers=allowed_containers,
            allowed_codecs=allowed_codecs,
        )
        if result.success and result.audio is not None:
            audio = result.audio
            payload = {
                "success": True,
                "audio": {
                    "source_file_type": audio.source_file_type,
                    "codec": audio.codec,
                    "channels": audio.channels,
                    "sample_rate_hz": audio.sample_rate_hz,
                    "duration_seconds": audio.duration_seconds,
                },
            }
        else:
            error = result.error
            payload = {
                "success": False,
                "error": {
                    "code": error.code if error is not None else "corrupt_audio",
                    "message": (
                        error.message
                        if error is not None
                        else "Audio validation failed."
                    ),
                },
            }
    except Exception:
        payload = {
            "success": False,
            "error": {
                "code": "decoder_worker_failed",
                "message": "The isolated audio decoder could not complete validation.",
            },
        }

    try:
        send_connection.send(payload)
    except (BrokenPipeError, OSError):
        pass
    finally:
        send_connection.close()
