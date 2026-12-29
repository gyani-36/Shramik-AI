from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


TTSLanguage = Literal["en", "te", "tenglish"]


@dataclass(frozen=True, repr=False)
class TTSRequest:
    text: str = field(repr=False)
    language: TTSLanguage

    def __repr__(self) -> str:
        return f"TTSRequest(language={self.language!r}, text_length={len(self.text)})"


@dataclass(frozen=True, repr=False)
class BackendSynthesis:
    audio_bytes: bytes = field(repr=False)
    media_type: str
    format: str
    duration_seconds: float
    sample_rate_hz: int
    channels: int

    def __repr__(self) -> str:
        return (
            "BackendSynthesis("
            f"media_type={self.media_type!r}, "
            f"format={self.format!r}, "
            f"size_bytes={len(self.audio_bytes)})"
        )


class TTSBackendError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class TTSError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str


class TTSResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool
    media_type: str | None = None
    format: str | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    sample_rate_hz: int | None = Field(default=None, ge=1)
    channels: int | None = Field(default=None, ge=1)
    voice_id: str | None = None
    processing_time_ms: int = Field(ge=0)
    error: TTSError | None = None

    @model_validator(mode="after")
    def validate_result_state(self) -> "TTSResponse":
        if self.success and (
            self.error is not None
            or self.media_type is None
            or self.format is None
            or self.duration_ms is None
        ):
            raise ValueError("Successful TTS responses require audio metadata.")
        if not self.success and self.error is None:
            raise ValueError("Failed TTS responses require a structured error.")
        return self


@dataclass(frozen=True, repr=False)
class TTSSynthesisResult:
    response: TTSResponse
    audio_bytes: bytes | None = field(default=None, repr=False)

    def __repr__(self) -> str:
        return (
            "TTSSynthesisResult("
            f"success={self.response.success}, "
            f"size_bytes={len(self.audio_bytes) if self.audio_bytes else 0})"
        )
