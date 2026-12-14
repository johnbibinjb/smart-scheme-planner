"""Vector storage adapters: deterministic filtering and safe construction."""

from __future__ import annotations

import pytest

from ai.config import AIConfig
from ai.errors import AIUnavailable
from ai.retrieval.store import (
    ChromaVectorStore,
    InMemoryVectorStore,
    build_vector_store,
)

ITEMS = [
    ("a", [1.0, 0.0], "Synthetic solar passage", {"status": "verified", "scheme": "A", "year": 2026}),
    ("b", [0.0, 1.0], "Synthetic drainage passage", {"status": "draft", "scheme": "B", "year": 2025}),
    (
        "c",
        [0.9, 0.1],
        "Synthetic solar passage two",
        {"status": "verified", "scheme": "C", "year": 2026},
    ),
]


def _populate(store: InMemoryVectorStore) -> None:
    store.upsert(
        ids=[item[0] for item in ITEMS],
        embeddings=[item[1] for item in ITEMS],
        documents=[item[2] for item in ITEMS],
        metadatas=[item[3] for item in ITEMS],
    )


def test_query_orders_by_cosine_similarity_and_respects_top_k() -> None:
    store = InMemoryVectorStore()
    _populate(store)

    matches = store.query([1.0, 0.0], top_k=2)

    assert [match.id for match in matches] == ["a", "c"]
    assert matches[0].score == 1.0
    assert matches[0].distance == 0.0
    assert store.count() == 3


def test_metadata_filters_support_in_ne_eq_and_and_or() -> None:
    store = InMemoryVectorStore()
    _populate(store)

    assert [match.id for match in store.query([1.0, 0.0], top_k=5, where={"scheme": {"$in": ["A"]}})] == ["a"]
    assert [match.id for match in store.query([1.0, 0.0], top_k=5, where={"year": {"$ne": 2025}})] == ["a", "c"]
    assert [match.id for match in store.query([0.0, 1.0], top_k=5, where={"status": {"$eq": "draft"}})] == ["b"]
    assert [
        match.id
        for match in store.query(
            [1.0, 0.0],
            top_k=5,
            where={"$and": [{"status": "verified"}, {"year": 2026}]},
        )
    ] == ["a", "c"]
    assert [
        match.id
        for match in store.query(
            [1.0, 0.0],
            top_k=5,
            where={"$or": [{"scheme": "B"}, {"scheme": "C"}]},
        )
    ] == ["c", "b"]


def test_delete_removes_matching_metadata() -> None:
    store = InMemoryVectorStore()
    _populate(store)

    store.delete(where={"scheme": "A"})

    assert store.count() == 2
    assert "a" not in [match.id for match in store.query([1.0, 0.0], top_k=5)]


def test_batch_length_mismatch_is_rejected() -> None:
    store = InMemoryVectorStore()
    with pytest.raises(ValueError, match="batch lengths"):
        store.upsert(ids=["a"], embeddings=[[1.0]], documents=["x"], metadatas=[])


def test_memory_store_requires_the_explicit_development_flag() -> None:
    with pytest.raises(AIUnavailable, match="only permitted for development"):
        build_vector_store(AIConfig(vector_store_backend="memory"))

    store = build_vector_store(
        AIConfig(vector_store_backend="memory", allow_hash_embeddings=True)
    )
    assert isinstance(store, InMemoryVectorStore)


def test_unknown_vector_backend_is_reported() -> None:
    with pytest.raises(AIUnavailable, match="Unknown vector store backend"):
        build_vector_store(AIConfig(vector_store_backend="unknown"))


def test_chroma_persists_chunks_across_adapter_reopen(tmp_path) -> None:
    """The persistent adapter must survive a process-style reopen.

    This verifies the Chroma directory contract locally. Provisioning a
    production disk and restarting the hosted service remains a deployment
    smoke test.
    """

    directory = str(tmp_path / "chroma")
    first = ChromaVectorStore(directory, "persistence_test")
    first.upsert(
        ids=["chunk-1"],
        embeddings=[[1.0, 0.0, 0.0]],
        documents=["[SYNTHETIC] persisted guideline passage"],
        metadatas=[
            {
                "guideline_document_id": "synthetic-document",
                "verification_status": "verified",
                "is_synthetic": True,
            }
        ],
    )
    assert first.count() == 1

    reopened = ChromaVectorStore(directory, "persistence_test")
    matches = reopened.query(
        [1.0, 0.0, 0.0],
        top_k=1,
        where={"verification_status": "verified"},
    )

    assert reopened.count() == 1
    assert [match.id for match in matches] == ["chunk-1"]
    assert matches[0].score == 1.0
    assert matches[0].metadata["guideline_document_id"] == "synthetic-document"
