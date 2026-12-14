"""PDF ingestion: page text, OCR fallback and safe rejection of bad files."""

from __future__ import annotations

import pytest

from ai.config import AIConfig
from ai.errors import DocumentExtractionError, OCRUnavailable
from ai.ingestion.pdf import extract_pdf_bytes

fitz = pytest.importorskip("fitz", reason="PyMuPDF is a production dependency")


def _pdf(pages: list[str]) -> bytes:
    document = fitz.open()
    try:
        for text in pages:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text, fontsize=11)
        return document.tobytes()
    finally:
        document.close()


def _text_config(ai_config):
    return ai_config.with_overrides(ocr_enabled=False)


def test_embedded_text_is_extracted_page_by_page(ai_config) -> None:
    data = _pdf(
        [
            (
                "Synthetic detailed project report for solar rooftop lighting. "
                "This page contains enough embedded text for extraction."
            ),
            "Synthetic second page describing the technical estimate and approvals.",
        ]
    )

    extraction = extract_pdf_bytes(data, _text_config(ai_config))

    assert extraction.page_count == 2
    assert extraction.ocr_used is False
    assert [page.page_no for page in extraction.pages] == [1, 2]
    assert all(page.extraction_method == "text_layer" for page in extraction.pages)
    assert "Synthetic detailed project report" in extraction.pages[0].text
    assert "technical estimate" in extraction.text


def test_empty_and_invalid_files_are_rejected() -> None:
    with pytest.raises(DocumentExtractionError, match="empty"):
        extract_pdf_bytes(b"", _text_config(AIConfig()))

    with pytest.raises(DocumentExtractionError, match="not a valid PDF"):
        extract_pdf_bytes(b"not a pdf", _text_config(AIConfig()))


def test_page_limit_is_enforced(ai_config) -> None:
    data = _pdf(["Synthetic page one with sufficient text for extraction.", "Synthetic page two."])
    config = _text_config(ai_config).with_overrides(max_pdf_pages=1)

    with pytest.raises(DocumentExtractionError, match="page limit|pages; the limit"):
        extract_pdf_bytes(data, config)


def test_scanned_page_uses_ocr_and_records_confidence(ai_config) -> None:
    data = _pdf([""])
    calls: list[bytes] = []

    def fake_ocr(png: bytes, _config) -> tuple[str, float | None]:
        calls.append(png)
        return "Synthetic OCR eligibility text from a scanned page.", 0.88

    extraction = extract_pdf_bytes(
        data,
        ai_config.with_overrides(ocr_enabled=True),
        ocr=fake_ocr,
    )

    assert extraction.ocr_used is True
    page = extraction.pages[0]
    assert page.extraction_method == "ocr"
    assert page.ocr_confidence == 0.88
    assert "Synthetic OCR eligibility" in page.text
    assert calls and calls[0].startswith(b"\x89PNG")


def test_unavailable_ocr_is_reported_without_losing_the_document(ai_config) -> None:
    data = _pdf([""])

    def unavailable(_png: bytes, _config) -> tuple[str, float | None]:
        raise OCRUnavailable("Tesseract OCR is not installed; scanned pages cannot be read")

    extraction = extract_pdf_bytes(
        data,
        ai_config.with_overrides(ocr_enabled=True),
        ocr=unavailable,
    )

    page = extraction.pages[0]
    assert page.text == ""
    assert page.extraction_method == "text_layer"
    assert any("Tesseract OCR is not installed" in warning for warning in page.warnings)
    assert any("Page 1:" in warning for warning in extraction.warnings)


def test_failed_ocr_is_reported_without_losing_the_document(ai_config) -> None:
    data = _pdf([""])

    def broken(_png: bytes, _config) -> tuple[str, float | None]:
        raise RuntimeError("synthetic OCR failure")

    extraction = extract_pdf_bytes(
        data,
        ai_config.with_overrides(ocr_enabled=True),
        ocr=broken,
    )

    assert extraction.pages[0].text == ""
    assert any("OCR failed" in warning for warning in extraction.pages[0].warnings)


def test_ocr_disabled_is_explicit_for_a_scanned_page(ai_config) -> None:
    data = _pdf([""])

    extraction = extract_pdf_bytes(data, _text_config(ai_config))

    assert extraction.ocr_used is False
    assert extraction.pages[0].text == ""
    assert any("OCR is disabled" in warning for warning in extraction.pages[0].warnings)


def test_page_characters_are_truncated_to_the_configured_limit(ai_config) -> None:
    data = _pdf(["Synthetic " + "text " * 200])
    config = _text_config(ai_config).with_overrides(max_page_characters=80)

    extraction = extract_pdf_bytes(data, config)

    assert len(extraction.pages[0].text) <= 80
