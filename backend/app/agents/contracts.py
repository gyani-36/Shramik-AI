from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    _document_processor_ocr_performed: bool | None = PrivateAttr(default=None)

    reference_id: str = Field(min_length=1)
    document_type: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    extracted_text: str | None = None

    @field_validator("reference_id")
    @classmethod
    def require_reference_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reference_id must not be blank")
        return value

    def _set_document_processor_ocr_status(self, performed: bool) -> None:
        self._document_processor_ocr_performed = performed

    def _get_document_processor_ocr_status(self) -> bool | None:
        return self._document_processor_ocr_performed


class AIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    worker_message: str = Field(min_length=1)
    preferred_language: str | None = None
    conversation_id: str | None = None
    wage_details: dict[str, Any] | None = None
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("worker_message")
    @classmethod
    def require_worker_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("worker_message must not be blank")
        return value

    @field_validator("preferred_language", "conversation_id")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class AIResponse(BaseModel):
    contract_version: str = "1"
    success: bool
    detected_language: str | None = None
    detected_intent: str | None = None
    agent_type: str
    complaint_category: str | None = None
    extracted_entities: dict[str, Any] | None = None
    wage_analysis: dict[str, Any] | None = None
    safety_analysis: dict[str, Any] | None = None
    compliance_analysis: dict[str, Any] | None = None
    evidence_analysis: dict[str, Any] | None = None
    missing_information: list[str] = Field(default_factory=list)
    worker_response: str | None = None
    report: dict[str, Any] | None = None
    error: dict[str, str] | None = None
