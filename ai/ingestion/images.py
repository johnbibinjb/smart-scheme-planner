"""Image document OCR (PNG/JPEG) with the same page contract as PDFs."""

from __future__ import annotations

from io import BytesIO

from ai.config import AIConfig
from ai.errors import DocumentExtractionError, OCRUnavailable
from ai.ingestion.pdf import OCRCallable, PDFExtraction, PDFPage, tesseract_ocr
from ai.text import clean_text, truncate

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"


def extract_image_bytes(
    data: bytes,
    config: AIConfig,
    *,
    ocr: OCRCallable | None = None,
) -> PDFExtraction:
    """Read an uploaded image through OCR; never invent text for a blank image."""

    if not data:
        raise DocumentExtractionError("The image file is empty")
    if not data.startswith((PNG_SIGNATURE, JPEG_SIGNATURE)):
        raise DocumentExtractionError("The uploaded file is not a valid PNG or JPEG image")
    if not config.ocr_enabled:
        raise DocumentExtractionError(
            "OCR is disabled, so image documents cannot be read"
        )

    png = _as_png(data)
    try:
        text, confidence = (ocr or tesseract_ocr)(png, config)
    except OCRUnavailable:
        raise
    except Exception as exc:
        raise DocumentExtractionError("The image could not be read by OCR") from exc

    cleaned = clean_text(text)
    if not cleaned:
        return PDFExtraction(
            pages=(
                PDFPage(
                    page_no=1,
                    text="",
                    extraction_method="ocr",
                    ocr_confidence=confidence,
                    warnings=("OCR produced no text for this image.",),
                ),
            ),
            page_count=1,
            ocr_used=True,
            warnings=("OCR produced no text for this image.",),
        )
    return PDFExtraction(
        pages=(
            PDFPage(
                page_no=1,
                text=truncate(cleaned, config.max_page_characters),
                extraction_method="ocr",
                ocr_confidence=confidence,
            ),
        ),
        page_count=1,
        ocr_used=True,
    )


def _as_png(data: bytes) -> bytes:
    if data.startswith(PNG_SIGNATURE):
        return data
    try:
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - Pillow is a production dependency
        raise OCRUnavailable("Pillow is not installed; JPEG OCR is unavailable") from exc
    try:
        image = Image.open(BytesIO(data))
        output = BytesIO()
        image.convert("RGB").save(output, format="PNG")
    except Exception as exc:
        raise DocumentExtractionError("The JPEG image could not be decoded") from exc
    return output.getvalue()


__all__ = ["extract_image_bytes"]
