"""Image ingestion reads through OCR and never invents text for a blank image."""

from __future__ import annotations

from io import BytesIO

import pytest

from ai.config import AIConfig
from ai.errors import DocumentExtractionError, OCRUnavailable
from ai.ingestion.images import extract_image_bytes

PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic-png-body"


def test_empty_image_is_rejected() -> None:
    with pytest.raises(DocumentExtractionError, match="empty"):
        extract_image_bytes(b"", AIConfig())


def test_invalid_image_signature_is_rejected() -> None:
    with pytest.raises(DocumentExtractionError, match="not a valid PNG or JPEG"):
        extract_image_bytes(b"not-an-image", AIConfig())


def test_ocr_disabled_rejects_image_documents(ai_config) -> None:
    config = ai_config.with_overrides(ocr_enabled=False)
    with pytest.raises(DocumentExtractionError, match="OCR is disabled"):
        extract_image_bytes(PNG, config)


def test_png_is_read_through_ocr(ai_config) -> None:
    config = ai_config.with_overrides(ocr_enabled=True)
    received: list[bytes] = []

    def fake_ocr(png: bytes, _config) -> tuple[str, float | None]:
        received.append(png)
        return "Synthetic scanned DPR text.", 0.77

    extraction = extract_image_bytes(PNG, config, ocr=fake_ocr)

    assert extraction.page_count == 1
    assert extraction.ocr_used is True
    page = extraction.pages[0]
    assert page.page_no == 1
    assert page.extraction_method == "ocr"
    assert page.ocr_confidence == 0.77
    assert "Synthetic scanned DPR text." == page.text
    assert received == [PNG]


def test_blank_ocr_result_is_explicit(ai_config) -> None:
    config = ai_config.with_overrides(ocr_enabled=True)

    extraction = extract_image_bytes(
        PNG,
        config,
        ocr=lambda _png, _config: ("   ", None),
    )

    assert extraction.pages[0].text == ""
    assert extraction.pages[0].warnings == ("OCR produced no text for this image.",)
    assert extraction.warnings == ("OCR produced no text for this image.",)


def test_unavailable_ocr_is_not_hidden(ai_config) -> None:
    config = ai_config.with_overrides(ocr_enabled=True)

    def unavailable(_png: bytes, _config) -> tuple[str, float | None]:
        raise OCRUnavailable("Tesseract OCR is not installed; scanned pages cannot be read")

    with pytest.raises(OCRUnavailable):
        extract_image_bytes(PNG, config, ocr=unavailable)


def test_other_ocr_failures_are_reported_safely(ai_config) -> None:
    config = ai_config.with_overrides(ocr_enabled=True)

    def broken(_png: bytes, _config) -> tuple[str, float | None]:
        raise RuntimeError("synthetic OCR failure with sensitive detail")

    with pytest.raises(DocumentExtractionError, match="could not be read by OCR"):
        extract_image_bytes(PNG, config, ocr=broken)


def test_jpeg_is_converted_to_png_before_ocr(ai_config) -> None:
    Image = pytest.importorskip("PIL.Image", reason="Pillow is a production dependency")
    config = ai_config.with_overrides(ocr_enabled=True)

    buffer = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format="JPEG")
    data = buffer.getvalue()
    assert data.startswith(b"\xff\xd8\xff")
    received: list[bytes] = []

    def fake_ocr(png: bytes, _config) -> tuple[str, float | None]:
        received.append(png)
        return "Synthetic JPEG OCR text.", None

    extraction = extract_image_bytes(data, config, ocr=fake_ocr)

    assert extraction.pages[0].text == "Synthetic JPEG OCR text."
    assert received and received[0].startswith(b"\x89PNG")
