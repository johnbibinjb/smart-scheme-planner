"""Clause-aware, citation-preserving chunking for guideline documents."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from ai.config import AIConfig
from ai.ingestion.pdf import PDFPage
from ai.text import clean_text

PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
HEADING = re.compile(r"^(?:\d+(?:\.\d+)*\.?|[A-Z][A-Z .&()-]{4,})$")


@dataclass(frozen=True)
class GuidelineMetadata:
    guideline_document_id: str
    document_title: str
    scheme_id: str | None
    scheme_code: str | None
    scheme_name: str | None
    scheme_version_id: str | None
    guideline_version: str | None
    department: str | None
    source_url: str | None
    publication_date: str | None
    effective_from: str | None
    effective_to: str | None
    retrieval_date: str
    verification_status: str
    is_synthetic: bool
    language: str = "en"


@dataclass(frozen=True)
class ClauseSpan:
    clause_id: str | None
    clause_no: str | None
    heading: str | None
    page_from: int
    page_to: int


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str
    page_from: int
    page_to: int
    section_title: str | None
    clause_id: str | None = None
    clause_no: str | None = None
    metadata: GuidelineMetadata | None = None
    warnings: tuple[str, ...] = field(default_factory=tuple)

    def vector_metadata(self) -> dict[str, str | int | float | bool]:
        if self.metadata is None:
            raise ValueError("chunk metadata is required before indexing")
        meta = self.metadata
        payload: dict[str, str | int | float | bool] = {
            "guideline_document_id": meta.guideline_document_id,
            "document_title": meta.document_title,
            "guideline_version": meta.guideline_version or "",
            "department": meta.department or "",
            "source_url": meta.source_url or "",
            "publication_date": meta.publication_date or "",
            "effective_from": meta.effective_from or "",
            "effective_to": meta.effective_to or "",
            "retrieval_date": meta.retrieval_date,
            "verification_status": meta.verification_status,
            "is_synthetic": meta.is_synthetic,
            "language": meta.language,
            "page_from": self.page_from,
            "page_to": self.page_to,
            "section_title": self.section_title or "",
            "clause_id": self.clause_id or "",
            "clause_no": self.clause_no or "",
            "chunk_index": self.index,
        }
        if meta.scheme_id:
            payload["scheme_id"] = meta.scheme_id
        if meta.scheme_code:
            payload["scheme_code"] = meta.scheme_code
        if meta.scheme_name:
            payload["scheme_name"] = meta.scheme_name
        if meta.scheme_version_id:
            payload["scheme_version_id"] = meta.scheme_version_id
        return payload


def chunk_pages(
    pages: Sequence[PDFPage],
    metadata: GuidelineMetadata,
    config: AIConfig,
    *,
    clauses: Sequence[ClauseSpan] = (),
) -> list[TextChunk]:
    """Split pages into overlapping chunks, attaching the best matching clause."""

    if config.chunk_chars < 200:
        raise ValueError("chunk_chars must be at least 200")
    overlap = max(0, min(config.chunk_overlap_chars, config.chunk_chars // 2))
    chunks: list[TextChunk] = []
    index = 0

    page_by_no = {page.page_no: page for page in pages}
    if clauses:
        for clause in clauses:
            selected = [
                page_by_no[number]
                for number in range(clause.page_from, clause.page_to + 1)
                if number in page_by_no
            ]
            if not selected:
                continue
            body = "\n\n".join(page.text for page in selected if page.text.strip())
            if not body.strip():
                continue
            for piece in _split_text(body, config.chunk_chars, overlap):
                chunks.append(
                    TextChunk(
                        index=index,
                        text=piece,
                        page_from=clause.page_from,
                        page_to=clause.page_to,
                        section_title=clause.heading,
                        clause_id=clause.clause_id,
                        clause_no=clause.clause_no,
                        metadata=metadata,
                    )
                )
                index += 1
        if chunks:
            return chunks

    # No reviewed clause spans yet: chunk by page and detect a heading in the
    # page text. The officer can still trace every chunk to its exact page.
    for page in pages:
        body = clean_text(page.text)
        if not body:
            continue
        heading = _detect_heading(body)
        for piece in _split_text(body, config.chunk_chars, overlap):
            chunks.append(
                TextChunk(
                    index=index,
                    text=piece,
                    page_from=page.page_no,
                    page_to=page.page_no,
                    section_title=heading,
                    metadata=metadata,
                )
            )
            index += 1

    return chunks


def _detect_heading(body: str) -> str | None:
    for line in body.splitlines()[:6]:
        candidate = line.strip()
        if 4 <= len(candidate) <= 120 and HEADING.match(candidate):
            return candidate
    return None


def _split_text(body: str, limit: int, overlap: int) -> list[str]:
    body = clean_text(body)
    if not body:
        return []
    if len(body) <= limit:
        return [body]

    pieces: list[str] = []
    start = 0
    length = len(body)
    while start < length:
        end = min(start + limit, length)
        if end < length:
            boundary = max(
                body.rfind("\n\n", start, end),
                body.rfind(". ", start, end),
                body.rfind("; ", start, end),
            )
            if boundary > start + limit // 3:
                end = boundary + 1
        piece = body[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return pieces


def metadata_from_values(
    *,
    guideline_document_id: str,
    title: str,
    scheme_id: str | None,
    scheme_code: str | None,
    scheme_name: str | None,
    scheme_version_id: str | None,
    version_label: str | None,
    department: str | None,
    source_url: str | None,
    publication_date: date | None,
    effective_from: date | None,
    effective_to: date | None,
    verification_status: str,
    is_synthetic: bool,
    language: str = "en",
) -> GuidelineMetadata:
    return GuidelineMetadata(
        guideline_document_id=guideline_document_id,
        document_title=title,
        scheme_id=scheme_id,
        scheme_code=scheme_code,
        scheme_name=scheme_name,
        scheme_version_id=scheme_version_id,
        guideline_version=version_label,
        department=department,
        source_url=source_url,
        publication_date=publication_date.isoformat() if publication_date else None,
        effective_from=effective_from.isoformat() if effective_from else None,
        effective_to=effective_to.isoformat() if effective_to else None,
        retrieval_date=date.today().isoformat(),
        verification_status=verification_status,
        is_synthetic=is_synthetic,
        language=language,
    )


__all__ = [
    "ClauseSpan",
    "GuidelineMetadata",
    "TextChunk",
    "chunk_pages",
    "metadata_from_values",
]
