"""Chunking must preserve page, clause and citation metadata exactly."""

from __future__ import annotations

from datetime import date

import pytest

from ai.ingestion.chunking import (
    ClauseSpan,
    TextChunk,
    chunk_pages,
    metadata_from_values,
)
from ai.ingestion.pdf import PDFPage


def page(number: int, text: str) -> PDFPage:
    return PDFPage(page_no=number, text=text, extraction_method="text_layer")


def test_pages_are_chunked_with_page_and_heading_metadata(ai_config) -> None:
    pages = [
        page(
            1,
            "ELIGIBILITY CRITERIA\n\n"
            "The applicant must be a synthetic local body.\n\n"
            "The project cost must be at least 500000.",
        ),
    ]
    chunks = chunk_pages(pages, None, ai_config)  # type: ignore[arg-type]

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.index == 0
    assert chunk.page_from == 1
    assert chunk.page_to == 1
    assert chunk.section_title == "ELIGIBILITY CRITERIA"
    assert chunk.clause_id is None
    assert chunk.clause_no is None
    assert "synthetic local body" in chunk.text


def test_long_text_is_split_within_the_limit_and_overlaps(ai_config) -> None:
    body = "Synthetic eligibility sentence for overlap testing. " * 40
    chunks = chunk_pages([page(1, body)], None, ai_config)  # type: ignore[arg-type]

    assert len(chunks) > 1
    assert all(len(chunk.text) <= ai_config.chunk_chars for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    assert chunks[0].text[-20:] in chunks[1].text


def test_clause_spans_attach_clause_and_multi_page_metadata(
    ai_config, guideline_metadata
) -> None:
    pages = [
        page(1, "Clause four point two begins with a synthetic eligibility condition."),
        page(2, "Clause four point two continues with a synthetic evidence requirement."),
    ]
    clauses = [
        ClauseSpan(
            clause_id="bbbbbbbb-bbbb-bbbb-bbbb-000000000001",
            clause_no="4.2",
            heading="Eligibility",
            page_from=1,
            page_to=2,
        )
    ]

    chunks = chunk_pages(
        pages, guideline_metadata, ai_config, clauses=clauses
    )

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.page_from == 1
    assert chunk.page_to == 2
    assert chunk.clause_id == "bbbbbbbb-bbbb-bbbb-bbbb-000000000001"
    assert chunk.clause_no == "4.2"
    assert chunk.section_title == "Eligibility"
    assert "page one" not in chunk.text
    assert "synthetic eligibility condition" in chunk.text
    assert "synthetic evidence requirement" in chunk.text


def test_unmatched_clause_span_falls_back_to_page_chunks(
    ai_config, guideline_metadata
) -> None:
    pages = [page(1, "Synthetic page text that is not covered by the reviewed clause.")]
    clauses = [
        ClauseSpan(
            clause_id="bbbbbbbb-bbbb-bbbb-bbbb-000000000009",
            clause_no="9.9",
            heading="Unrelated",
            page_from=9,
            page_to=9,
        )
    ]

    chunks = chunk_pages(pages, guideline_metadata, ai_config, clauses=clauses)

    assert len(chunks) == 1
    assert chunks[0].page_from == 1
    assert chunks[0].page_to == 1
    assert chunks[0].clause_id is None
    assert chunks[0].clause_no is None


def test_blank_pages_are_skipped(ai_config) -> None:
    pages = [page(1, "   \n\n  "), page(2, "Synthetic text on the second page.")]
    chunks = chunk_pages(pages, None, ai_config)  # type: ignore[arg-type]

    assert [chunk.page_from for chunk in chunks] == [2]


def test_vector_metadata_carries_source_identity_and_optional_scheme_keys(
    ai_config, guideline_metadata
) -> None:
    chunk = TextChunk(
        index=3,
        text="Synthetic clause text.",
        page_from=12,
        page_to=13,
        section_title="Eligibility",
        clause_id="bbbbbbbb-bbbb-bbbb-bbbb-000000000001",
        clause_no="4.2",
        metadata=guideline_metadata,
    )
    payload = chunk.vector_metadata()

    assert payload["guideline_document_id"] == guideline_metadata.guideline_document_id
    assert payload["document_title"] == "[SYNTHETIC] Test Guideline"
    assert payload["scheme_code"] == "SYN-TEST-01"
    assert payload["scheme_version_id"] == guideline_metadata.scheme_version_id
    assert payload["clause_no"] == "4.2"
    assert payload["page_from"] == 12
    assert payload["page_to"] == 13
    assert payload["verification_status"] == "verified"
    assert payload["is_synthetic"] is True
    assert payload["chunk_index"] == 3


def test_vector_metadata_without_source_metadata_is_rejected() -> None:
    chunk = TextChunk(
        index=0,
        text="Synthetic text.",
        page_from=1,
        page_to=1,
        section_title=None,
    )
    with pytest.raises(ValueError, match="metadata is required"):
        chunk.vector_metadata()


def test_metadata_from_values_converts_dates_and_defaults(ai_config) -> None:
    metadata = metadata_from_values(
        guideline_document_id="aaaaaaaa-aaaa-aaaa-aaaa-000000000002",
        title="[SYNTHETIC] Converted Guideline",
        scheme_id=None,
        scheme_code=None,
        scheme_name=None,
        scheme_version_id=None,
        version_label=None,
        department=None,
        source_url=None,
        publication_date=date(2026, 4, 1),
        effective_from=date(2026, 4, 1),
        effective_to=date(2027, 3, 31),
        verification_status="draft",
        is_synthetic=True,
    )

    assert metadata.publication_date == "2026-04-01"
    assert metadata.effective_from == "2026-04-01"
    assert metadata.effective_to == "2027-03-31"
    assert metadata.retrieval_date == date.today().isoformat()
    assert metadata.language == "en"
    assert metadata.is_synthetic is True


def test_chunk_size_below_the_safe_minimum_is_rejected(ai_config) -> None:
    tiny = ai_config.with_overrides(chunk_chars=100)
    with pytest.raises(ValueError, match="at least 200"):
        chunk_pages([page(1, "Synthetic text.")], None, tiny)  # type: ignore[arg-type]
