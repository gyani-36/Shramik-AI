# Document OCR setup

The document processor is a separate Person 3 utility. It accepts document
bytes and returns extracted text and provenance; it does not read arbitrary
filesystem paths, upload files, or send raw document bytes to Gemini.

## Python dependencies

Install backend Python dependencies from `backend/requirements.txt`. The
processor uses Pillow for image decoding, PyMuPDF for PDF text extraction and
page rendering, and pytesseract as the Python interface to Tesseract.

PyMuPDF is dual-licensed under AGPL-3.0 or a commercial Artifex license.
Review the applicable licensing obligations before distributing the
application.

## Native Tesseract requirements

The Tesseract executable and traineddata are not Python packages and are not
installed or downloaded by this project.

### Windows installation

Follow the [official Tesseract installation documentation](https://tesseract-ocr.github.io/tessdoc/Installation.html#windows)
to the current Windows installer information maintained at
[Tesseract at UB Mannheim](https://github.com/stweil/tesseract/wiki). Choose
the installer appropriate for the machine (normally 64-bit Windows) and use
the suggested dedicated Tesseract directory. Do not install it into a
pre-existing directory containing unrelated files: the installer information
warns that its uninstaller can remove the whole installation directory.

The installer may not put Tesseract on `PATH`. Add the directory containing
`tesseract.exe` to the Windows user or system `Path`, then restart VS Code,
the terminal, or the backend service so it inherits the updated environment.
For a temporary PowerShell session, set it before starting the backend:

```powershell
$env:Path = 'C:\Program Files\Tesseract-OCR;' + $env:Path
Get-Command tesseract | Select-Object -ExpandProperty Source
```

The application discovers the executable with Python's
`shutil.which("tesseract")`, then invokes the discovered executable with
`--list-langs`. It does not expose a `TESSERACT_CMD` setting. Setting
`pytesseract.pytesseract.tesseract_cmd` alone is not sufficient because the
application's preflight still requires `tesseract` on the process `PATH`.
Use the same `PATH` for the process that runs the backend.

### English and Telugu language data

Install both `eng.traineddata` and `tel.traineddata` into the Tesseract
`tessdata` directory (commonly
`C:\Program Files\Tesseract-OCR\tessdata`). If the installer offers language
data choices, select English and Telugu. Otherwise, obtain matching files
from the official [Tesseract data-files guide](https://github.com/tesseract-ocr/tessdoc/blob/main/Data-Files.md)
or [tessdata_fast models](https://github.com/tesseract-ocr/tessdata_fast),
then place the two files in that `tessdata` directory. The Tesseract guide
recommends `tessdata_fast` for the common Tesseract 4/5 LSTM use case; the
processor requests both languages as `eng+tel`.

If language data is stored separately from the executable's default data
directory, configure `TESSDATA_PREFIX` in the backend process environment.
For example, if the files are at `D:\OCR\tessdata\eng.traineddata` and
`D:\OCR\tessdata\tel.traineddata`, set the prefix to the parent directory:

```powershell
$env:TESSDATA_PREFIX = 'D:\OCR'
```

The expected layout is
`<TESSDATA_PREFIX>\tessdata\eng.traineddata` and
`<TESSDATA_PREFIX>\tessdata\tel.traineddata`. Confirm this with the exact
Tesseract installation before starting the backend.

### Runtime and Python checks

Run these commands in the same PowerShell environment used to launch the
backend. `Get-Command` confirms which executable will be found on `PATH`:

```powershell
Get-Command tesseract | Select-Object -ExpandProperty Source
tesseract --version
tesseract --list-langs
```

The language list must include exact entries `eng` and `tel`. In the backend
directory, verify the Python wrappers and libraries import in the selected
virtual environment:

```powershell
.\.venv\Scripts\python.exe -c "import PIL, pymupdf, pytesseract; print('OCR Python imports OK')"
```

The processor checks for the executable and both languages before running OCR
and returns structured errors if either requirement is missing; it does not
silently fall back to English only. The runtime errors are
`ocr_engine_unavailable` for a missing/unstartable executable and
`ocr_language_data_missing` when `eng` or `tel` is absent.

### Real OCR validation procedure

Do not treat the existing mocked OCR tests as runtime or accuracy verification.
Use authorized, anonymized or synthetic printed scans with known ground truth;
do not use real worker documents unless their use has been explicitly
authorized. Keep scans and ground-truth files outside the repository, for
example under
`$env:LOCALAPPDATA\ShramikAI\ocr-validation\`. Do not add them as test
fixtures, stage them, or commit them. Existing unit tests generate their
document bytes in memory and mock Tesseract output.

After the executable, language data, and Python imports pass the checks above:

1. Prepare separate English and Telugu scanned documents with human-verified
   ground-truth text. Use clear printed text (not handwriting), representative
   layouts, and a consistent scan resolution such as 300 DPI. Include numeric
   fields such as dates and amounts only as synthetic or anonymized values.
2. From `backend`, run the processor against one scan at a time. Set
   `OCR_SAMPLE_PATH` to a local file outside the repository. This command
   reports status and lengths, never extracted contents:

   ```powershell
   $env:OCR_SAMPLE_PATH = Join-Path $env:LOCALAPPDATA 'ShramikAI\ocr-validation\sample-en.png'
   @'
   import os
   from pathlib import Path
   from app.agents.document_processor import DocumentProcessor

   path = Path(os.environ["OCR_SAMPLE_PATH"])
   result = DocumentProcessor().process_bytes(path.read_bytes(), filename=path.name)
   print({
       "success": result.success,
       "extraction_method": result.extraction_method,
       "languages_used": result.languages_used,
       "ocr_performed": result.ocr_performed,
       "text_char_count": len(result.extracted_text),
       "warnings": result.warnings,
       "error_code": result.error.code if result.error else None,
   })
   '@ | .\.venv\Scripts\python.exe -
   ```

3. Repeat with the Telugu scan and any mixed English/Telugu layouts needed for
   the intended workflow. For an image-only PDF, verify each page reports OCR;
   a searchable PDF may correctly use embedded text instead.
4. Compare the returned text locally with its ground truth. Normalize Unicode
   consistently and calculate character error rate (CER) and word error rate
   (WER); record the document type, language, scan conditions, and metrics,
   not the document contents. As an initial pilot gate for clean printed
   300-DPI scans, target English CER <= 5% and WER <= 10%, and Telugu CER <=
   10% and WER <= 20%. Treat these as proposed acceptance thresholds, not
   measured accuracy. Require exact recognition of any critical amount/date
   fields before considering them for downstream use; otherwise require human
   verification.
5. For clean supported scans, require `success=True`, `ocr_performed=True`,
   `extraction_method="OCR"`, nonempty text, and `languages_used` containing
   both `eng` and `tel`. Investigate any warnings. In particular,
   `no_text_found`, `pdf_repaired_during_parsing`, or
   `pdf_page_render_downscaled` should not be silently accepted for a clean
   sample. For negative checks, confirm missing executable/data and corrupt or
   unsupported input produce structured failures rather than success-shaped
   output.

The processor does not log extracted text. Keep validation output limited to
the summary above: do not print or paste extracted contents into terminal logs,
issue trackers, or chat. Remove local validation scans and ground truth when
they are no longer needed. No real English or Telugu OCR accuracy is verified
until these steps have been run successfully against representative samples.

The `document_processing` metadata produced by
`DocumentProcessingResult.to_evidence_reference` records extraction
provenance for inspection, but metadata alone never establishes that OCR ran.
The helper sets a private, non-serialized status on the `EvidenceReference`;
EvidenceAgent uses that status and strips the metadata from the Gemini prompt.
Keep this server-created `EvidenceReference` instance when constructing the
internal `AIRequest`. Serializing and reloading it intentionally loses the
trusted OCR status, and a client-supplied metadata claim cannot restore it.

## Supported input and safeguards

The initial byte-input allowlist is PDF, JPEG, PNG, TIFF, and BMP. The
processor validates extension, MIME type when supplied, and file signature;
enforces file, page, image-dimension and pixel limits; and uses in-memory
processing rather than application-managed temporary files. OCR operations
have per-call and per-document time limits. Defaults are 10 MiB per file, 12
PDF pages/TIFF frames, 10,000 pixels per image dimension, 40 million pixels per
image, 1,000,000 extracted text characters, 20 seconds per OCR call, and 90
seconds total OCR time per document.

Password-protected PDFs and unsupported formats are rejected. A valid blank
document is a successful extraction with empty text and a `no_text_found`
warning; invalid or corrupt documents return structured errors. The caller
must authorize a document before forwarding its extracted text to
`EvidenceAgent`. OCR text is unverified document content, not a confirmed
payroll or legal fact.
