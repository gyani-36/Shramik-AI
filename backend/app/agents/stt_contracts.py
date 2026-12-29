from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


LanguageHint = Literal["en", "te"]
DetectedLanguage = Literal["en", "te", "unknown"]


@dataclass(frozen=True, repr=False)
class STTRequest:
    audio_bytes: bytes = field(repr=False)
    filename: str
    content_type: str | None = None
    language_hint: LanguageHint | None = None

    def __repr__(self) -> str:
        return f"STTRequest(size_bytes={len(self.audio_bytes)})"


@dataclass(frozen=True, repr=False)
class BackendSegment:
    start_seconds: float
    end_seconds: float
    text: str

    def __repr__(self) -> str:
        return (
            "BackendSegment("
            f"start_seconds={self.start_seconds}, "
            f"end_seconds={self.end_seconds}, "
            f"text_length={len(self.text)})"
        )


@dataclass(frozen=True, repr=False)
class BackendTranscription:
    text: str
    detected_language: str | None = None
    language_probability: float | None = None
    segments: tuple[BackendSegment, ...] = ()
    duration_seconds: float | None = None

    def __repr__(self) -> str:
        return (
            "BackendTranscription("
            f"language={self.detected_language!r}, "
            f"text_length={len(self.text)}, "
            f"segment_count={len(self.segments)})"
        )


class STTBackendError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class STTError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str


class TranscriptionSegment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_seconds: float = Field(ge=0, allow_inf_nan=False)
    end_seconds: float = Field(ge=0, allow_inf_nan=False)
    text: str = Field(repr=False)

    @model_validator(mode="after")
    def validate_order(self) -> "TranscriptionSegment":
        if self.end_seconds < self.start_seconds:
            raise ValueError("end_seconds must not be before start_seconds")
        return self


class STTResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool
    transcription: str | None = Field(default=None, repr=False)
    detected_language: DetectedLanguage | None = None
    language_probability: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
    )
    segments: list[TranscriptionSegment] = Field(default_factory=list)
    duration_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    processing_time_ms: int = Field(ge=0)
    error: STTError | None = None

    @model_validator(mode="after")
    def validate_result_state(self) -> "STTResponse":
        if self.success and (self.error is not None or self.transcription is None):
            raise ValueError("Successful STT responses require transcription only.")
        if not self.success and self.error is None:
            raise ValueError("Failed STT responses require a structured error.")
        return self
