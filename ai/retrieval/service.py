"""Retrieval service: embed, search, filter and assemble citations."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from ai.config import AIConfig
from ai.embeddings.base import EmbeddingProvider
from ai.errors import AIError
from ai.ingestion.chunking import TextChunk
from ai.retrieval.store import VectorMatch, VectorStore
from ai.text import truncate

logger = logging.getLogger("schemewise.ai.retrieval")

SEARCH_FAILED_WARNING = (
    "Guideline search failed. Planning output must be treated as evidence-incomplete."
)


@dataclass(frozen=True)
class Citation:
    guideline_document_id: str
    document_title: str
    scheme_id: str | None
    scheme_name: str | None
    scheme_version_id: str | None
    guideline_version: str | None
    source_url: str | None
    clause_id: str | None
    clause_no: str | None
    page_from: int
    page_to: int
    section_title: str | None
    effective_from: str | None
    effective_to: str | None
    verification_status: str
    is_synthetic: bool
    excerpt: str


@dataclass(frozen=True)
class RetrievedPassage:
    vector_id: str
    text: str
    score: float
    citation: Citation


@dataclass(frozen=True)
class RetrievalResult:
    passages: tuple[RetrievedPassage, ...] = ()
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def citations(self) -> tuple[Citation, ...]:
        return tuple(passage.citation for passage in self.passages)

    @property
    def context(self) -> str:
        return "\n\n".join(
            f"[{passage.citation.document_title} p.{passage.citation.page_from}] "
            f"{passage.text}"
            for passage in self.passages
        )


class RetrievalService:
    def __init__(
        self,
        *,
        embedder: EmbeddingProvider,
        store: VectorStore,
        config: AIConfig,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.config = config

    def index_chunks(self, chunks: Sequence[TextChunk]) -> list[str]:
        if not chunks:
            return []
        vector_ids = [str(uuid.uuid4()) for _ in chunks]
        texts = [chunk.text for chunk in chunks]
        embeddings: list[list[float]] = []
        for start in range(0, len(texts), self.config.embedding_batch_size):
            embeddings.extend(
                self.embedder.embed_documents(
                    texts[start : start + self.config.embedding_batch_size]
                )
            )
        self.store.upsert(
            ids=vector_ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=[chunk.vector_metadata() for chunk in chunks],
        )
        return vector_ids

    def delete_document(self, guideline_document_id: str) -> None:
        self.store.delete(where={"guideline_document_id": guideline_document_id})

    def search(
        self,
        query: str,
        *,
        scheme_version_ids: Sequence[str] | None = None,
        scheme_ids: Sequence[str] | None = None,
        on_date: date | None = None,
        top_k: int | None = None,
        allow_synthetic: bool = False,
    ) -> RetrievalResult:
        if not query.strip():
            return RetrievalResult(warnings=("No retrieval query was supplied.",))
        where: dict[str, object] = {}
        conditions: list[dict[str, object]] = [
            {"verification_status": "verified"},
        ]
        if scheme_version_ids:
            conditions.append({"scheme_version_id": {"$in": list(scheme_version_ids)}})
        if scheme_ids:
            conditions.append({"scheme_id": {"$in": list(scheme_ids)}})
        if len(conditions) == 1:
            where = conditions[0]
        else:
            where = {"$and": conditions}

        try:
            matches = self.store.query(
                self.embedder.embed_query(query),
                top_k=max((top_k or self.config.retrieval_top_k) * 3, 10),
                where=where,
            )
        except AIError:
            raise
        except Exception:
            logger.exception("guideline retrieval failed")
            return RetrievalResult(warnings=(SEARCH_FAILED_WARNING,))

        selected = [
            match
            for match in matches
            if match.score > self.config.retrieval_min_score
            and _is_effective(match.metadata, on_date or date.today())
            and (allow_synthetic or not bool(match.metadata.get("is_synthetic")))
        ]
        passages = tuple(
            RetrievedPassage(
                vector_id=match.id,
                text=truncate(match.text, self.config.chunk_chars),
                score=match.score,
                citation=_citation(match),
            )
            for match in selected[: top_k or self.config.retrieval_top_k]
        )
        warnings: list[str] = []
        if not passages:
            warnings.append(
                "No verified, effective guideline passage matched this query. "
                "Do not treat this as evidence that no requirement exists."
            )
        return RetrievalResult(passages=passages, warnings=tuple(warnings))


def _is_effective(metadata: Mapping[str, object], on_date: date) -> bool:
    effective_from = str(metadata.get("effective_from") or "")
    effective_to = str(metadata.get("effective_to") or "")
    if effective_from and effective_from > on_date.isoformat():
        return False
    return not (effective_to and effective_to <= on_date.isoformat())


def _citation(match: VectorMatch) -> Citation:
    metadata = match.metadata
    return Citation(
        guideline_document_id=str(metadata.get("guideline_document_id") or ""),
        document_title=str(metadata.get("document_title") or ""),
        scheme_id=_optional(metadata.get("scheme_id")),
        scheme_name=_optional(metadata.get("scheme_name")),
        scheme_version_id=_optional(metadata.get("scheme_version_id")),
        guideline_version=_optional(metadata.get("guideline_version")),
        source_url=_optional(metadata.get("source_url")),
        clause_id=_optional(metadata.get("clause_id")),
        clause_no=_optional(metadata.get("clause_no")),
        page_from=int(metadata.get("page_from") or 0),
        page_to=int(metadata.get("page_to") or 0),
        section_title=_optional(metadata.get("section_title")),
        effective_from=_optional(metadata.get("effective_from")),
        effective_to=_optional(metadata.get("effective_to")),
        verification_status=str(metadata.get("verification_status") or ""),
        is_synthetic=bool(metadata.get("is_synthetic")),
        excerpt=truncate(match.text, 360),
    )


def _optional(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


__all__ = ["Citation", "RetrievalResult", "RetrievalService", "RetrievedPassage"]
