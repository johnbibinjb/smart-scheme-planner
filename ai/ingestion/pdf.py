"""Safe PDF text extraction with page-level OCR fallback.

PyMuPDF is imported lazily so the API can start without optional AI packages.
A page with too little embedded text is rendered and sent to Tesseract. If OCR
is unavailable, the page is returned with a warning and an empty text layer; it
is never silently treated as having no requirements.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from ai.config import AIConfig
from ai.errors import AIUnavailable, DocumentExtractionError, OCRUnavailable
from ai.text import clean_text, truncate

logger = logging.getLogger("schemewise.ai.pdf")

MIN_TEXT_CHARACTERS = 40
OCR_DPI = 220
OCR_TIMEOUT_SECONDS = 90


@dataclass(frozen=True)
class PDFPage:
    page_no: int
    text: str
    extraction_method: str
    ocr_confidence: float | None = None
    width_px: int | None = None
    height_px: int | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PDFExtraction:
    pages: tuple[PDFPage, ...]
    page_count: int
    ocr_used: bool
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def text(self) -> str:
        return "\n\n".join(page.text for page in self.pages if page.text.strip())


OCRCallable = Callable[[bytes, AIConfig], tuple[str, float | None]]


def extract_pdf_bytes(
    data: bytes,
    config: AIConfig,
    *,
    ocr: OCRCallable | None = None,
) -> PDFExtraction:
    """Extract page text from a PDF, with OCR only where the text layer is thin."""

    if not data:
        raise DocumentExtractionError("The PDF file is empty")
    if b"%PDF-" not in data[:2048]:
        raise DocumentExtractionError("The uploaded file is not a valid PDF")

    try:
        import fitz  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - installed in deployment
        raise AIUnavailable(
            "PyMuPDF is not installed; PDF extraction is unavailable"
        ) from exc

    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentExtractionError("The PDF could not be opened") from exc

    try:
        if document.needs_pass:
            raise DocumentExtractionError("Password-protected PDFs are not accepted")
        page_count = int(document.page_count)
        if page_count <= 0:
            raise DocumentExtractionError("The PDF contains no pages")
        if page_count > config.max_pdf_pages:
            raise DocumentExtractionError(
                f"The PDF has {page_count} pages; the limit is {config.max_pdf_pages}"
            )

        ocr_page = ocr or tesseract_ocr
        pages: list[PDFPage] = []
        warnings: list[str] = []
        ocr_used = False

        for index in range(page_count):
            page = document.load_page(index)
            raw_text = clean_text(page.get_text("text") or "")
            page_warnings: list[str] = []
            method = "text_layer"
            confidence: float | None = None
            width_px = height_px = None

            if len(raw_text) < MIN_TEXT_CHARACTERS and config.ocr_enabled:
                try:
                    pixmap = page.get_pixmap(dpi=OCR_DPI, alpha=False)
                    width_px, height_px = int(pixmap.width), int(pixmap.height)
                    ocr_text, confidence = ocr_page(pixmap.tobytes("png"), config)
                    ocr_text = clean_text(ocr_text)
                    if ocr_text:
                        raw_text = ocr_text
                        method = "ocr"
                        ocr_used = True
                    else:
                        page_warnings.append("OCR produced no text for this page.")
                except OCRUnavailable as exc:
                    page_warnings.append(str(exc))
                    warnings.append(f"Page {index + 1}: {exc}")
                except Exception:  # noqa: BLE001 - OCR failure must not lose the document
                    logger.warning("OCR failed for page %s", index + 1)
                    page_warnings.append("OCR failed; only embedded text is available.")
            elif len(raw_text) < MIN_TEXT_CHARACTERS:
                page_warnings.append(
                    "The page has very little embedded text and OCR is disabled."
                )

            pages.append(
                PDFPage(
                    page_no=index + 1,
                    text=truncate(raw_text, config.max_page_characters),
                    extraction_method=method,
                    ocr_confidence=confidence,
                    width_px=width_px,
                    height_px=height_px,
                    warnings=tuple(page_warnings),
                )
            )

        return PDFExtraction(
            pages=tuple(pages),
            page_count=page_count,
            ocr_used=ocr_used,
            warnings=tuple(warnings),
        )
    finally:
        document.close()


def tesseract_ocr(png: bytes, config: AIConfig) -> tuple[str, float | None]:
    """Run Tesseract through pytesseract, falling back to its CLI."""

    try:
        import pytesseract  # type: ignore[import-not-found]
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError:
        return _tesseract_cli(png, config)

    try:
        image = Image.open(BytesIO(png))
        data = pytesseract.image_to_data(
            image,
            lang=config.ocr_languages,
            output_type=pytesseract.Output.DICT,
            timeout=OCR_TIMEOUT_SECONDS,
        )
        confidences = [
            float(conf)
            for text, conf in zip(data.get("text", []), data.get("conf", []), strict=False)
            if text and str(text).strip() and str(conf).lstrip("-").isdigit() and float(conf) >= 0
        ]
        text = pytesseract.image_to_string(
            image, lang=config.ocr_languages, timeout=OCR_TIMEOUT_SECONDS
        )
        confidence = round(sum(confidences) / len(confidences) / 100, 4) if confidences else None
        return text, confidence
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRUnavailable(
            "Tesseract OCR is not installed; scanned pages cannot be read"
        ) from exc
    except RuntimeError as exc:
        raise OCRUnavailable("Tesseract OCR timed out") from exc
    except Exception as exc:  # noqa: BLE001
        logger.warning("pytesseract failed: %s", type(exc).__name__)
        return _tesseract_cli(png, config)


def _tesseract_cli(png: bytes, config: AIConfig) -> tuple[str, float | None]:
    executable = config.tesseract_command
    if not shutil.which(executable):
        raise OCRUnavailable(
            "Tesseract OCR is not installed; scanned pages cannot be read"
        )

    with tempfile.TemporaryDirectory(prefix="schemewise-ocr-") as directory:
        source = Path(directory) / "page.png"
        source.write_bytes(png)
        try:
            result = subprocess.run(
                [
                    executable,
                    str(source),
                    "stdout",
                    "-l",
                    config.ocr_languages,
                ],
                capture_output=True,
                check=False,
                timeout=OCR_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise OCRUnavailable("Tesseract OCR timed out") from exc
        if result.returncode != 0:
            raise OCRUnavailable("Tesseract OCR failed for this page")
        return result.stdout.decode("utf-8", errors="replace"), None


__all__ = ["PDFExtraction", "PDFPage", "extract_pdf_bytes", "tesseract_ocr"]
