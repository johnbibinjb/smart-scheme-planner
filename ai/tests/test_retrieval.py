"""Retrieval filters must never surface unverified, superseded or synthetic text."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from ai.embeddings.base import HashEmbeddingProvider
from ai.ingestion.chunking import TextChunk
from ai.retrieval.service import RetrievalService
from ai.retrieval.store import InMemoryVectorStore


def _chunk(index: int, metadata, **overrides) -> TextChunk:
    values = {
        "index": index,
        "text": "Synthetic solar rooftop passage for a panchayat building.",
        "page_from": index + 1,
        "page_to": index + 1,
        "section_title": "Synthetic section",
        "clause_id": "bbbbbbbb-bbbb-bbbb-bbbb-000000000001",
        "clause_no": "4.2",
        "metadata": metadata,
    }
    values.update(overrides)
    return TextChunk(**values)


def _service(ai_config) -> RetrievalService:
    return RetrievalService(
        embedder=HashEmbeddingProvider(ai_config.embedding_dimension),
        store=InMemoryVectorStore(),
        config=ai_config,
    )


def _chunks(metadata) -> list[TextChunk]:
    return [
        _chunk(0, replace(metadata, guideline_version="v1", is_synthetic=False)),
        _chunk(
            1,
            replace(
                metadata,
                guideline_version="expired",
                effective_to="2026-05-01",
                is_synthetic=False,
            ),
        ),
        _chunk(
            2,
            replace(
                metadata,
                guideline_version="draft",
                verification_status="draft",
                is_synthetic=False,
            ),
        ),
        _chunk(3, replace(metadata, guideline_version="synthetic", is_synthetic=True)),
        _chunk(
            4,
            replace(
                metadata,
                guideline_version="future",
                effective_from="2027-01-01",
                is_synthetic=False,
            ),
        ),
    ]


def test_index_and_search_returns_only_verified_effective_non_synthetic_passages(
    ai_config, guideline_metadata
) -> None:
    service = _service(ai_config)
    ids = service.index_chunks(_chunks(guideline_metadata))

    assert len(ids) == 5
    result = service.search("solar rooftop", on_date=date(2026, 7, 1))

    assert len(result.passages) == 1
    passage = result.passages[0]
    assert passage.citation.document_title == "[SYNTHETIC] Test Guideline"
    assert passage.citation.guideline_version == "v1"
    assert passage.citation.clause_no == "4.2"
    assert passage.citation.page_from == 1
    assert passage.citation.verification_status == "verified"
    assert passage.citation.is_synthetic is False
    assert "solar rooftop" in passage.citation.excerpt
    assert result.warnings == ()


def test_synthetic_passages_are_opt_in(ai_config, guideline_metadata) -> None:
    service = _service(ai_config)
    service.index_chunks(_chunks(guideline_metadata))

    result = service.search(
        "solar rooftop", on_date=date(2026, 7, 1), allow_synthetic=True
    )

    assert {passage.citation.guideline_version for passage in result.passages} == {
        "v1",
        "synthetic",
    }


def test_scheme_version_filter_is_applied_before_ranking(
    ai_config, guideline_metadata
) -> None:
    service = _service(ai_config)
    service.index_chunks(
        [
            _chunk(
                0,
                replace(guideline_metadata, scheme_version_id="version-a", is_synthetic=False),
            ),
            _chunk(
                1,
                replace(guideline_metadata, scheme_version_id="version-b", is_synthetic=False),
            ),
        ]
    )

    result = service.search(
        "solar rooftop",
        scheme_version_ids=["version-b"],
        on_date=date(2026, 7, 1),
    )

    assert len(result.passages) == 1
    assert result.passages[0].citation.scheme_version_id == "version-b"


def test_empty_query_and_no_match_return_explicit_warnings(ai_config, guideline_metadata) -> None:
    service = _service(ai_config)
    service.index_chunks(_chunks(guideline_metadata))

    empty = service.search("   ")
    assert empty.passages == ()
    assert "No retrieval query" in empty.warnings[0]

    missing = service.search("completely unrelated drainage query", on_date=date(2026, 7, 1))
    assert missing.passages == ()
    assert "No verified, effective guideline passage" in missing.warnings[0]
    assert "not treat this as evidence" in missing.warnings[0]


def test_configurable_score_floor_excludes_weak_evidence(ai_config, guideline_metadata) -> None:
    service = _service(ai_config.with_overrides(retrieval_min_score=0.99))
    service.index_chunks(_chunks(guideline_metadata))

    result = service.search("solar rooftop", on_date=date(2026, 7, 1))

    assert result.passages == ()
    assert "No verified, effective guideline passage" in result.warnings[0]


def test_top_k_limits_passages(ai_config, guideline_metadata) -> None:
    config = ai_config.with_overrides(retrieval_top_k=1)
    service = _service(config)
    service.index_chunks(_chunks(guideline_metadata))

    result = service.search("solar rooftop", on_date=date(2026, 7, 1), allow_synthetic=True)

    assert len(result.passages) == 1


def test_deleting_a_document_removes_its_vectors(ai_config, guideline_metadata) -> None:
    service = _service(ai_config)
    service.index_chunks(_chunks(guideline_metadata))

    service.delete_document(guideline_metadata.guideline_document_id)
    result = service.search("solar rooftop", on_date=date(2026, 7, 1))

    assert result.passages == ()


def test_store_failure_is_reported_as_evidence_incomplete(ai_config) -> None:
    class BrokenStore(InMemoryVectorStore):
        def query(self, embedding, *, top_k, where=None):  # type: ignore[override]
            raise RuntimeError("synthetic vector store failure")

    service = RetrievalService(
        embedder=HashEmbeddingProvider(ai_config.embedding_dimension),
        store=BrokenStore(),
        config=ai_config,
    )

    result = service.search("solar rooftop")

    assert result.passages == ()
    assert "Guideline search failed" in result.warnings[0]


def test_indexing_no_chunks_is_a_no_op(ai_config) -> None:
    assert _service(ai_config).index_chunks([]) == []
