from __future__ import annotations

import io
import math
import shutil
import subprocess
import time
import warnings
from pathlib import PurePath
from typing import Any, Literal

import pymupdf
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, PrivateAttr

from app.agents.contracts import EvidenceReference


ExtractionMethod = Literal["embedded_pdf_text", "OCR"]

_FILE_TYPES = {
    ".pdf": ("pdf", "application/pdf"),
    ".jpg": ("jpeg", "image/jpeg"),
    ".jpeg": ("jpeg", "image/jpeg"),
    ".png": ("png", "image/png"),
    ".tif": ("tiff", "image/tiff"),
    ".tiff": ("tiff", "image/tiff"),
    ".bmp": ("bmp", "image/bmp"),
}
_IMAGE_FORMATS = {
    "JPEG": ("jpeg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "TIFF": ("tiff", "image/tiff"),
    "BMP": ("bmp", "image/bmp"),
}
_OCR_LANGUAGES = ("eng", "tel")
_PROCESSOR_RESULT_TOKEN = object()


class DocumentProcessingError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class DocumentPageResult(BaseModel):
    page_number: int
    extraction_method: ExtractionMethod
    extracted_text: str
    warnings: list[str] = Field(default_factory=list)


class DocumentProcessingResult(BaseModel):
    _processor_result_state: tuple[object, bool] | None = PrivateAttr(default=None)

    success: bool
    extracted_text: str = ""
    source_file_type: str | None = None
    extraction_method: ExtractionMethod | None = None
    languages_used: list[str] = Field(default_factory=list)
    pages: list[DocumentPageResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    ocr_performed: bool = False
    error: DocumentProcessingError | None = None

    def to_evidence_reference(
        self,
        reference_id: str,
        *,
        document_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvidenceReference:
        if not self.success:
            raise ValueError("Failed document processing results cannot be forwarded.")
        processor_state = self._processor_result_state
        if (
            processor_state is None
            or processor_state[0] is not _PROCESSOR_RESULT_TOKEN
        ):
            raise ValueError("Only DocumentProcessor results can be forwarded.")
        trusted_ocr_performed = processor_state[1]

        reference_metadata = dict(metadata or {})
        if "document_processing" in reference_metadata:
            raise ValueError("document_processing metadata is reserved.")
        reference_metadata["document_processing"] = {
            "source_file_type": self.source_file_type,
            "extraction_method": self.extraction_method,
            "languages_used": list(self.languages_used),
            "ocr_performed": trusted_ocr_performed,
            "warnings": list(self.warnings),
            "pages": [
                {
                    "page_number": page.page_number,
                    "extraction_method": page.extraction_method,
                    "warnings": list(page.warnings),
                }
                for page in self.pages
            ],
        }
        reference = EvidenceReference(
            reference_id=reference_id,
            document_type=document_type,
            metadata=reference_metadata,
            extracted_text=self.extracted_text,
        )
        reference._set_document_processor_ocr_status(trusted_ocr_performed)
        return reference

    def _mark_as_processor_result(self, ocr_performed: bool) -> None:
        self._processor_result_state = (_PROCESSOR_RESULT_TOKEN, ocr_performed)


class _ProcessingFailure(Exception):
    def __init__(
        self, code: str, message: str, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class DocumentProcessor:
    def __init__(
        self,
        *,
        max_file_size_bytes: int = 10 * 1024 * 1024,
        max_pdf_pages: int = 12,
        max_image_pixels: int = 40_000_000,
        max_image_dimension: int = 10_000,
        max_extracted_text_chars: int = 1_000_000,
        pdf_ocr_dpi: int = 200,
        ocr_timeout_seconds: float = 20,
        max_ocr_seconds: float = 90,
        engine_check_timeout_seconds: float = 5,
    ) -> None:
        if min(
            max_file_size_bytes,
            max_pdf_pages,
            max_image_pixels,
            max_image_dimension,
            max_extracted_text_chars,
            pdf_ocr_dpi,
        ) <= 0:
            raise ValueError("Document processing limits must be positive.")
        if min(
            ocr_timeout_seconds,
            max_ocr_seconds,
            engine_check_timeout_seconds,
        ) <= 0:
            raise ValueError("Document processing timeouts must be positive.")

        self.max_file_size_bytes = max_file_size_bytes
        self.max_pdf_pages = max_pdf_pages
        self.max_image_pixels = max_image_pixels
        self.max_image_dimension = max_image_dimension
        self.max_extracted_text_chars = max_extracted_text_chars
        self.pdf_ocr_dpi = pdf_ocr_dpi
        self.ocr_timeout_seconds = ocr_timeout_seconds
        self.max_ocr_seconds = max_ocr_seconds
        self.engine_check_timeout_seconds = engine_check_timeout_seconds

    def process_bytes(
        self,
        data: bytes | bytearray | memoryview,
        *,
        filename: str,
        content_type: str | None = None,
    ) -> DocumentProcessingResult:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return self._failure(
                "invalid_input",
                "Document content must be supplied as bytes.",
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
            return self._failure("empty_input", "The supplied file is empty.")
        if input_size > self.max_file_size_bytes:
            return self._failure(
                "file_size_limit_exceeded",
                "The document exceeds the configured size limit.",
            )

        suffix = PurePath(filename).suffix.lower()
        file_type = _FILE_TYPES.get(suffix)
        if file_type is None:
            return self._failure(
                "unsupported_file_type",
                "The document type is not supported.",
            )
        source_file_type, expected_content_type = file_type
        if content_type is not None:
            normalized_content_type = content_type.split(";", 1)[0].strip().lower()
            if normalized_content_type != expected_content_type:
                return self._failure(
                    "content_type_mismatch",
                    "The file extension and content type do not match.",
                    source_file_type=source_file_type,
                )

        raw_data = data if isinstance(data, bytes) else bytes(data)
        if len(raw_data) > self.max_file_size_bytes:
            return self._failure(
                "file_size_limit_exceeded",
                "The document exceeds the configured size limit.",
            )
        if source_file_type == "pdf":
            if not raw_data.startswith(b"%PDF-"):
                return self._failure(
                    "invalid_signature",
                    "The file does not have a valid PDF signature.",
                    source_file_type=source_file_type,
                )
            return self._process_pdf(raw_data)

        return self._process_image(
            raw_data,
            expected_file_type=source_file_type,
            expected_content_type=expected_content_type,
        )

    def _process_pdf(self, raw_data: bytes) -> DocumentProcessingResult:
        try:
            document = pymupdf.open(stream=raw_data, filetype="pdf")
        except Exception:
            return self._failure(
                "corrupt_pdf",
                "The PDF could not be opened or parsed.",
                source_file_type="pdf",
            )

        try:
            if document.needs_pass:
                return self._failure(
                    "encrypted_pdf",
                    "Password-protected PDFs are not supported.",
                    source_file_type="pdf",
                )
            if document.page_count > self.max_pdf_pages:
                return self._failure(
                    "page_limit_exceeded",
                    "The PDF exceeds the configured page limit.",
                    source_file_type="pdf",
                )

            warnings_found: list[str] = []
            if getattr(document, "is_repaired", False):
                warnings_found.append("pdf_repaired_during_parsing")

            pages: list[DocumentPageResult] = []
            deadline: float | None = None
            extracted_char_count = 0
            for index in range(document.page_count):
                page = document.load_page(index)
                embedded_text = page.get_text("text", sort=True)
                if embedded_text.strip():
                    extracted_char_count += len(embedded_text)
                    if extracted_char_count > self.max_extracted_text_chars:
                        raise _ProcessingFailure(
                            "text_limit_exceeded",
                            "The extracted document text exceeds the configured limit.",
                        )
                    pages.append(
                        DocumentPageResult(
                            page_number=index + 1,
                            extraction_method="embedded_pdf_text",
                            extracted_text=embedded_text.strip(),
                        )
                    )
                    continue

                if not page.get_images(full=True):
                    pages.append(
                        DocumentPageResult(
                            page_number=index + 1,
                            extraction_method="embedded_pdf_text",
                            extracted_text="",
                        )
                    )
                    continue

                if deadline is None:
                    self._check_ocr_runtime()
                    deadline = time.monotonic() + self.max_ocr_seconds
                pixmap, page_warnings = self._render_pdf_page(page)
                image = Image.frombytes(
                    "RGB",
                    (pixmap.width, pixmap.height),
                    pixmap.samples,
                )
                page_text = self._run_ocr(image, deadline=deadline)
                extracted_char_count += len(page_text)
                if extracted_char_count > self.max_extracted_text_chars:
                    raise _ProcessingFailure(
                        "text_limit_exceeded",
                        "The extracted document text exceeds the configured limit.",
                    )
                pages.append(
                    DocumentPageResult(
                        page_number=index + 1,
                        extraction_method="OCR",
                        extracted_text=page_text.strip(),
                        warnings=page_warnings,
                    )
                )
                warnings_found.extend(page_warnings)

            return self._success("pdf", pages, warnings_found)
        except _ProcessingFailure as failure:
            return self._failure(
                failure.code,
                failure.message,
                source_file_type="pdf",
                details=failure.details,
            )
        except Exception:
            return self._failure(
                "corrupt_pdf",
                "The PDF could not be safely processed.",
                source_file_type="pdf",
            )
        finally:
            document.close()

    def _process_image(
        self,
        raw_data: bytes,
        *,
        expected_file_type: str,
        expected_content_type: str,
    ) -> DocumentProcessingResult:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                image_file = Image.open(io.BytesIO(raw_data))
                with image_file:
                    actual_file_type = _IMAGE_FORMATS.get(image_file.format or "")
                    if actual_file_type is None:
                        return self._failure(
                            "unsupported_file_type",
                            "The image format is not supported.",
                        )
                    if (
                        actual_file_type[0] != expected_file_type
                        or actual_file_type[1] != expected_content_type
                    ):
                        return self._failure(
                            "invalid_signature",
                            "The file extension and image signature do not match.",
                            source_file_type=expected_file_type,
                        )
                    frame_count = getattr(image_file, "n_frames", 1)
                    if frame_count > self.max_pdf_pages:
                        return self._failure(
                            "page_limit_exceeded",
                            "The image document exceeds the configured frame limit.",
                            source_file_type=expected_file_type,
                        )

                    deadline: float | None = None
                    pages: list[DocumentPageResult] = []
                    extracted_char_count = 0
                    for index in range(frame_count):
                        image_file.seek(index)
                        width, height = image_file.size
                        if (
                            width > self.max_image_dimension
                            or height > self.max_image_dimension
                            or width * height > self.max_image_pixels
                        ):
                            return self._failure(
                                "image_limit_exceeded",
                                "The image exceeds the configured dimensions or pixel limit.",
                                source_file_type=expected_file_type,
                            )
                        image_file.load()
                        image = ImageOps.exif_transpose(image_file.copy()).convert(
                            "RGB"
                        )
                        if deadline is None:
                            self._check_ocr_runtime()
                            deadline = time.monotonic() + self.max_ocr_seconds
                        text = self._run_ocr(image, deadline=deadline)
                        extracted_char_count += len(text)
                        if extracted_char_count > self.max_extracted_text_chars:
                            return self._failure(
                                "text_limit_exceeded",
                                "The extracted document text exceeds the configured limit.",
                                source_file_type=expected_file_type,
                            )
                        pages.append(
                            DocumentPageResult(
                                page_number=index + 1,
                                extraction_method="OCR",
                                extracted_text=text.strip(),
                            )
                        )
                    return self._success(expected_file_type, pages)
        except _ProcessingFailure as failure:
            return self._failure(
                failure.code,
                failure.message,
                source_file_type=expected_file_type,
                details=failure.details,
            )
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            return self._failure(
                "image_limit_exceeded",
                "The image exceeds Pillow's decompression safety limit.",
                source_file_type=expected_file_type,
            )
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
            return self._failure(
                "corrupt_image",
                "The image could not be opened or decoded.",
                source_file_type=expected_file_type,
            )

    def _render_pdf_page(self, page: Any) -> tuple[Any, list[str]]:
        rectangle = page.rect
        width_points = float(rectangle.width)
        height_points = float(rectangle.height)
        if (
            not math.isfinite(width_points)
            or not math.isfinite(height_points)
            or width_points <= 0
            or height_points <= 0
        ):
            raise _ProcessingFailure(
                "corrupt_pdf",
                "A PDF page has invalid dimensions.",
            )
        scale = self.pdf_ocr_dpi / 72
        warnings_found: list[str] = []
        width = width_points * scale
        height = height_points * scale
        scale = min(
            scale,
            self.max_image_dimension / width,
            self.max_image_dimension / height,
            (self.max_image_pixels / (width * height)) ** 0.5 * scale,
        )
        if not math.isfinite(scale) or scale <= 0:
            raise _ProcessingFailure(
                "image_limit_exceeded",
                "A PDF page cannot be rendered within the configured limits.",
            )
        if scale < self.pdf_ocr_dpi / 72:
            warnings_found.append("pdf_page_render_downscaled")
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            alpha=False,
        )
        if (
            pixmap.width > self.max_image_dimension
            or pixmap.height > self.max_image_dimension
            or pixmap.width * pixmap.height > self.max_image_pixels
        ):
            raise _ProcessingFailure(
                "image_limit_exceeded",
                "A PDF page exceeds the configured rendered-image limits.",
            )
        return pixmap, warnings_found

    def _check_ocr_runtime(self) -> None:
        executable = shutil.which("tesseract")
        if executable is None:
            raise _ProcessingFailure(
                "ocr_engine_unavailable",
                "Tesseract is not installed or is not available on PATH.",
            )
        try:
            completed = subprocess.run(
                [executable, "--list-langs"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.engine_check_timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise _ProcessingFailure(
                "ocr_engine_unavailable",
                "Tesseract is not installed or is not available on PATH.",
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise _ProcessingFailure(
                "processing_timeout",
                "Tesseract language-data detection timed out.",
            ) from exc
        except OSError as exc:
            raise _ProcessingFailure(
                "ocr_engine_unavailable",
                "Tesseract could not be started.",
            ) from exc

        if completed.returncode != 0:
            raise _ProcessingFailure(
                "ocr_engine_unavailable",
                "Tesseract could not report its installed language data.",
            )
        installed_languages = {
            line.strip()
            for line in completed.stdout.splitlines()
            if line.strip() in _OCR_LANGUAGES
        }
        missing_languages = sorted(set(_OCR_LANGUAGES) - installed_languages)
        if missing_languages:
            raise _ProcessingFailure(
                "ocr_language_data_missing",
                "Tesseract must have both English and Telugu language data installed.",
                details={"missing_languages": missing_languages},
            )

    def _run_ocr(self, image: Image.Image, *, deadline: float) -> str:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _ProcessingFailure(
                "processing_timeout",
                "Document OCR exceeded the configured time limit.",
            )
        timeout = min(self.ocr_timeout_seconds, remaining)
        try:
            return pytesseract.image_to_string(
                image,
                lang="+".join(_OCR_LANGUAGES),
                timeout=timeout,
            )
        except (TimeoutError, subprocess.TimeoutExpired) as exc:
            raise _ProcessingFailure(
                "processing_timeout",
                "Document OCR exceeded the configured time limit.",
            ) from exc
        except pytesseract.TesseractNotFoundError as exc:
            raise _ProcessingFailure(
                "ocr_engine_unavailable",
                "Tesseract is not installed or is not available on PATH.",
            ) from exc
        except RuntimeError as exc:
            if "timeout" in str(exc).lower():
                raise _ProcessingFailure(
                    "processing_timeout",
                    "Document OCR exceeded the configured time limit.",
                ) from exc
            raise _ProcessingFailure(
                "ocr_failed",
                "Tesseract could not recognize text in the document.",
            ) from exc

    @staticmethod
    def _success(
        source_file_type: str,
        pages: list[DocumentPageResult],
        warnings_found: list[str] | None = None,
    ) -> DocumentProcessingResult:
        extracted_text = "\n\n".join(
            page.extracted_text.strip()
            for page in pages
            if page.extracted_text.strip()
        )
        ocr_performed = any(page.extraction_method == "OCR" for page in pages)
        extraction_method: ExtractionMethod = (
            "OCR" if ocr_performed else "embedded_pdf_text"
        )
        warnings_list = list(dict.fromkeys(warnings_found or []))
        for page in pages:
            warnings_list.extend(
                warning
                for warning in page.warnings
                if warning not in warnings_list
            )
        if not extracted_text and "no_text_found" not in warnings_list:
            warnings_list.append("no_text_found")
        result = DocumentProcessingResult(
            success=True,
            extracted_text=extracted_text,
            source_file_type=source_file_type,
            extraction_method=extraction_method,
            languages_used=list(_OCR_LANGUAGES) if ocr_performed else [],
            pages=pages,
            warnings=warnings_list,
            ocr_performed=ocr_performed,
        )
        result._mark_as_processor_result(ocr_performed)
        return result

    @staticmethod
    def _failure(
        code: str,
        message: str,
        *,
        source_file_type: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> DocumentProcessingResult:
        return DocumentProcessingResult(
            success=False,
            source_file_type=source_file_type,
            error=DocumentProcessingError(
                code=code,
                message=message,
                details=details or {},
            ),
        )
