from __future__ import annotations

import io
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pymupdf
import pytest
from PIL import Image
from pydantic import ValidationError

from app.agents.contracts import AIRequest, EvidenceReference
from app.agents.document_processor import (
    DocumentProcessingResult,
    DocumentProcessor,
)
from app.agents.evidence_agent import EvidenceAgent
from app.agents.orchestrator import AIOrchestrator


def _pdf_bytes(
    *,
    page_texts: list[str] | None = None,
    image_bytes: bytes | None = None,
    page_count: int = 1,
    password: str | None = None,
) -> bytes:
    document = pymupdf.open()
    texts = page_texts or []
    for index in range(page_count):
        page = document.new_page()
        if index < len(texts) and texts[index]:
            page.insert_text((72, 72), texts[index])
        if image_bytes is not None and index == 0:
            page.insert_image(
                pymupdf.Rect(72, 100, 300, 240),
                stream=image_bytes,
            )
    output = io.BytesIO()
    if password is None:
        document.save(output)
    else:
        document.save(
            output,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="test-owner",
            user_pw=password,
        )
    document.close()
    return output.getvalue()


def _image_bytes(image_format: str = "PNG", size: tuple[int, int] = (32, 24)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "white").save(output, format=image_format)
    return output.getvalue()


def _mock_tesseract(
    monkeypatch: pytest.MonkeyPatch,
    *,
    text: str = "mock OCR output",
    languages: str = "eng\ntel",
) -> list[dict[str, Any]]:
    import app.agents.document_processor as processor_module

    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(processor_module.shutil, "which", lambda _: "tesseract")
    monkeypatch.setattr(
        processor_module.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout=f"List of available languages:\n{languages}\n",
        ),
    )

    def fake_image_to_string(image: Image.Image, *, lang: str, timeout: float) -> str:
        calls.append({"image": image, "lang": lang, "timeout": timeout})
        return text

    monkeypatch.setattr(
        processor_module.pytesseract,
        "image_to_string",
        fake_image_to_string,
    )
    return calls


def test_searchable_pdf_uses_embedded_text_without_ocr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.agents.document_processor as processor_module

    monkeypatch.setattr(
        processor_module.pytesseract,
        "image_to_string",
        lambda *args, **kwargs: pytest.fail("OCR should not run for searchable text"),
    )
    result = DocumentProcessor().process_bytes(
        _pdf_bytes(page_texts=["Worker wage statement"]),
        filename="wage.pdf",
        content_type="application/pdf",
    )

    assert result.success is True
    assert result.extracted_text == "Worker wage statement"
    assert result.source_file_type == "pdf"
    assert result.extraction_method == "embedded_pdf_text"
    assert result.languages_used == []
    assert result.pages[0].extraction_method == "embedded_pdf_text"
    assert result.ocr_performed is False


def test_scanned_pdf_uses_mocked_english_and_telugu_ocr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _mock_tesseract(monkeypatch, text="mocked Telugu: జీతం")
    processor = DocumentProcessor()
    result = processor.process_bytes(
        _pdf_bytes(image_bytes=_image_bytes()),
        filename="scan.pdf",
        content_type="application/pdf",
    )

    assert result.success is True
    assert result.extracted_text == "mocked Telugu: జీతం"
    assert result.extraction_method == "OCR"
    assert result.languages_used == ["eng", "tel"]
    assert result.ocr_performed is True
    assert result.pages[0].extraction_method == "OCR"
    assert calls[0]["lang"] == "eng+tel"


@pytest.mark.parametrize(
    ("image_format", "filename", "mock_text"),
    [
        ("JPEG", "worker.jpg", "mocked English wage text"),
        ("PNG", "worker.png", "mocked Telugu wage text: వేతనం"),
        ("TIFF", "worker.tiff", "mocked TIFF text"),
        ("BMP", "worker.bmp", "mocked BMP text"),
    ],
)
def test_images_use_mocked_ocr(
    monkeypatch: pytest.MonkeyPatch,
    image_format: str,
    filename: str,
    mock_text: str,
) -> None:
    calls = _mock_tesseract(monkeypatch, text=mock_text)
    result = DocumentProcessor().process_bytes(
        _image_bytes(image_format),
        filename=filename,
    )

    assert result.success is True
    assert result.extracted_text == mock_text
    assert result.source_file_type == image_format.lower()
    assert result.extraction_method == "OCR"
    assert result.languages_used == ["eng", "tel"]
    assert result.ocr_performed is True
    assert calls[0]["lang"] == "eng+tel"


def test_valid_blank_pdf_is_successful_and_distinct_from_invalid_empty_input() -> None:
    processor = DocumentProcessor()
    blank_pdf = processor.process_bytes(
        _pdf_bytes(),
        filename="blank.pdf",
    )
    zero_bytes = processor.process_bytes(b"", filename="blank.pdf")

    assert blank_pdf.success is True
    assert blank_pdf.extracted_text == ""
    assert "no_text_found" in blank_pdf.warnings
    assert blank_pdf.ocr_performed is False
    assert zero_bytes.success is False
    assert zero_bytes.error is not None
    assert zero_bytes.error.code == "empty_input"


def test_valid_image_with_no_recognized_text_is_successful(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_tesseract(monkeypatch, text="")
    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="blank.png",
    )

    assert result.success is True
    assert result.extracted_text == ""
    assert result.ocr_performed is True
    assert "no_text_found" in result.warnings


@pytest.mark.parametrize(
    ("data", "filename", "content_type", "expected_error"),
    [
        (b"%PDF-not-a-real-document", "bad.pdf", "application/pdf", "corrupt_pdf"),
        (b"not an image", "bad.png", "image/png", "corrupt_image"),
        (b"PK\x03\x04archive", "file.docx", None, "unsupported_file_type"),
        (_image_bytes("PNG"), "mismatch.jpg", "image/jpeg", "invalid_signature"),
    ],
)
def test_invalid_and_unsupported_documents_return_structured_errors(
    data: bytes,
    filename: str,
    content_type: str | None,
    expected_error: str,
) -> None:
    result = DocumentProcessor().process_bytes(
        data,
        filename=filename,
        content_type=content_type,
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == expected_error


def test_encrypted_pdf_is_rejected() -> None:
    result = DocumentProcessor().process_bytes(
        _pdf_bytes(password="secret"),
        filename="encrypted.pdf",
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == "encrypted_pdf"


def test_file_size_page_and_image_limits_are_enforced() -> None:
    oversized = DocumentProcessor(max_file_size_bytes=10).process_bytes(
        _pdf_bytes(),
        filename="large.pdf",
    )
    too_many_pages = DocumentProcessor(max_pdf_pages=1).process_bytes(
        _pdf_bytes(page_count=2),
        filename="many-pages.pdf",
    )
    image_too_large = DocumentProcessor(max_image_pixels=10).process_bytes(
        _image_bytes(size=(4, 4)),
        filename="large.png",
    )
    dimension_too_large = DocumentProcessor(max_image_dimension=3).process_bytes(
        _image_bytes(size=(4, 4)),
        filename="wide.png",
    )

    assert oversized.error is not None
    assert oversized.error.code == "file_size_limit_exceeded"
    assert too_many_pages.error is not None
    assert too_many_pages.error.code == "page_limit_exceeded"
    assert image_too_large.error is not None
    assert image_too_large.error.code == "image_limit_exceeded"
    assert dimension_too_large.error is not None
    assert dimension_too_large.error.code == "image_limit_exceeded"
    text_too_long = DocumentProcessor(max_extracted_text_chars=5).process_bytes(
        _pdf_bytes(page_texts=["long extracted text"]),
        filename="long.pdf",
    )
    assert text_too_long.error is not None
    assert text_too_long.error.code == "text_limit_exceeded"


def test_filename_cannot_be_used_as_a_filesystem_path() -> None:
    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="C:\\private\\worker.png",
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == "invalid_filename"


def test_missing_tesseract_executable_returns_structured_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.agents.document_processor as processor_module

    monkeypatch.setattr(processor_module.shutil, "which", lambda _: None)
    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="scan.png",
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == "ocr_engine_unavailable"
    assert "Tesseract" in result.error.message


@pytest.mark.parametrize(
    ("languages", "expected_missing"),
    [
        ("eng", ["tel"]),
        ("tel", ["eng"]),
        ("", ["eng", "tel"]),
    ],
)
def test_missing_tesseract_language_data_returns_structured_error(
    monkeypatch: pytest.MonkeyPatch,
    languages: str,
    expected_missing: list[str],
) -> None:
    _mock_tesseract(monkeypatch, languages=languages)
    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="scan.png",
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == "ocr_language_data_missing"
    assert result.error.details["missing_languages"] == expected_missing


def test_ocr_timeout_returns_structured_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _mock_tesseract(monkeypatch)

    def timeout(*args: Any, **kwargs: Any) -> str:
        raise RuntimeError("Tesseract process timeout")

    import app.agents.document_processor as processor_module

    monkeypatch.setattr(processor_module.pytesseract, "image_to_string", timeout)
    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="slow.png",
    )

    assert calls == []
    assert result.success is False
    assert result.error is not None
    assert result.error.code == "processing_timeout"


@pytest.mark.parametrize("fail_during_ocr", [False, True])
def test_pytesseract_temporary_files_are_cleaned_up(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    fail_during_ocr: bool,
) -> None:
    import app.agents.document_processor as processor_module

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(processor_module.shutil, "which", lambda _: "tesseract")
    monkeypatch.setattr(
        processor_module.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout="List of available languages:\neng\ntel\n",
        ),
    )

    def fake_run_tesseract(**kwargs: Any) -> None:
        output_path = Path(f"{kwargs['output_filename_base']}.txt")
        output_path.write_text("mock OCR output", encoding="utf-8")
        if fail_during_ocr:
            raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(
        processor_module.pytesseract.pytesseract,
        "run_tesseract",
        fake_run_tesseract,
    )

    result = DocumentProcessor().process_bytes(
        _image_bytes(),
        filename="memory-only.png",
    )

    assert result.success is not fail_during_ocr
    if fail_during_ocr:
        assert result.error is not None
        assert result.error.code == "processing_timeout"
    else:
        assert result.extracted_text == "mock OCR output"
    assert list(tmp_path.iterdir()) == []


def test_extraction_provenance_flows_to_evidence_agent_without_raw_bytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_tesseract(monkeypatch, text="Extracted wage amount INR 1000")
    raw_image = _image_bytes()
    processing = DocumentProcessor().process_bytes(
        raw_image,
        filename="proof.png",
    )
    reference = processing.to_evidence_reference(
        "proof-1",
        document_type="wage_statement",
    )
    model_response = (
        '{"documents":[{"reference_id":"proof-1","identified_type":"wage_statement",'
        '"relevant_dates":[],"amounts":["1000"],"employer_details":null,'
        '"clarity_notes":[]}],"summary":"Extracted statement",'
        '"relevant_evidence":["proof-1"],"missing_information":[]}'
    )

    class FakeModels:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def generate_content(self, **kwargs: Any) -> SimpleNamespace:
            self.calls.append(kwargs)
            return SimpleNamespace(text=model_response)

    models = FakeModels()
    evidence_agent = EvidenceAgent(
        api_key="test-key",
        client=SimpleNamespace(models=models),
    )

    class LanguageStub:
        def understand(
            self, query: str, context: dict[str, Any] | None = None
        ) -> dict[str, Any]:
            return {
                "ok": True,
                "agent": "language",
                "data": {"intent": "evidence", "language": "English"},
                "error": None,
            }

    request = AIRequest(
        worker_message="Review this wage document",
        evidence_references=[reference],
    )
    serialized_request = request.model_dump(mode="json")
    assert "_document_processor_ocr_performed" not in str(serialized_request)
    restored_request = AIRequest.model_validate(serialized_request)
    assert (
        restored_request.evidence_references[0]._get_document_processor_ocr_status()
        is None
    )
    result = AIOrchestrator(
        language_agent=LanguageStub(),
        evidence_agent=evidence_agent,
    ).handle_request(request)

    assert result["success"] is True
    assert result["evidence_analysis"]["ocr_performed"] is True
    assert "Extracted wage amount INR 1000" in models.calls[0]["contents"]
    assert "document_processing" not in models.calls[0]["contents"]
    assert all(
        not isinstance(value, (bytes, bytearray, memoryview))
        for value in models.calls[0].values()
    )
    assert repr(raw_image) not in models.calls[0]["contents"]


def test_manually_created_success_result_cannot_mint_trusted_provenance() -> None:
    result = DocumentProcessingResult(
        success=True,
        extracted_text="caller supplied text",
        extraction_method="OCR",
        languages_used=["eng", "tel"],
        ocr_performed=True,
    )

    with pytest.raises(ValueError, match="Only DocumentProcessor results"):
        result.to_evidence_reference("forged-result")


def test_mutating_display_status_cannot_change_trusted_ocr_provenance() -> None:
    result = DocumentProcessor().process_bytes(
        _pdf_bytes(page_texts=["embedded text"]),
        filename="searchable.pdf",
    )
    result.ocr_performed = True

    reference = result.to_evidence_reference("embedded-1")

    assert reference._get_document_processor_ocr_status() is False
    assert reference.metadata["document_processing"]["ocr_performed"] is False


def test_forged_document_processing_metadata_cannot_claim_ocr() -> None:
    response_text = (
        '{"documents":[{"reference_id":"forged-1"}],"summary":"Evidence reviewed",'
        '"relevant_evidence":["forged-1"],"missing_information":[]}'
    )

    class FakeModels:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def generate_content(self, **kwargs: Any) -> SimpleNamespace:
            self.calls.append(kwargs)
            return SimpleNamespace(text=response_text)

    models = FakeModels()
    with pytest.raises(ValidationError):
        EvidenceReference.model_validate(
            {
                "reference_id": "forged-private-field",
                "_document_processor_ocr_performed": True,
            }
        )
    forged_reference = EvidenceReference(
        reference_id="forged-1",
        extracted_text="caller supplied text",
        metadata={"document_processing": {"ocr_performed": True}},
    )
    request = AIRequest(
        worker_message="Review this document",
        evidence_references=[forged_reference],
    )
    assert request.model_dump(mode="json")["evidence_references"][0]["metadata"][
        "document_processing"
    ]["ocr_performed"] is True
    assert request.evidence_references[0]._get_document_processor_ocr_status() is None

    class LanguageStub:
        def understand(
            self, query: str, context: dict[str, Any] | None = None
        ) -> dict[str, Any]:
            return {
                "ok": True,
                "agent": "language",
                "data": {"intent": "evidence", "language": "English"},
                "error": None,
            }

    response = AIOrchestrator(
        language_agent=LanguageStub(),
        evidence_agent=EvidenceAgent(
            api_key="test-key",
            client=SimpleNamespace(models=models),
        ),
    ).handle_request(request)

    assert response["success"] is True
    assert response["evidence_analysis"]["ocr_performed"] is False
    assert "document_processing" not in models.calls[0]["contents"]
