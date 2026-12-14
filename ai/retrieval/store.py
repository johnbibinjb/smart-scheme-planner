"""Persistent vector storage adapters for guideline chunks.

ChromaDB is the production store. The in-memory implementation exists only so
retrieval logic can be tested deterministically; it is never selected implicitly
in production.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from ai.config import AIConfig
from ai.errors import AIUnavailable

logger = logging.getLogger("schemewise.ai.vector_store")

MetadataValue = str | int | float | bool
Metadata = Mapping[str, MetadataValue]


@dataclass(frozen=True)
class VectorMatch:
    id: str
    text: str
    metadata: dict[str, Any]
    score: float
    distance: float | None = None


@runtime_checkable
class VectorStore(Protocol):
    def upsert(
        self,
        *,
        ids: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        documents: Sequence[str],
        metadatas: Sequence[Metadata],
    ) -> None: ...

    def query(
        self,
        embedding: Sequence[float],
        *,
        top_k: int,
        where: Mapping[str, Any] | None = None,
    ) -> list[VectorMatch]: ...

    def delete(self, *, where: Mapping[str, Any]) -> None: ...

    def count(self) -> int: ...


def _safe_metadata(metadata: Metadata) -> dict[str, MetadataValue]:
    clean: dict[str, MetadataValue] = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or not key:
            continue
        if isinstance(value, bool | int | float | str):
            clean[key] = value
        elif value is not None:
            clean[key] = str(value)
    return clean


def _matches(metadata: Mapping[str, Any], where: Mapping[str, Any] | None) -> bool:
    if not where:
        return True
    for key, expected in where.items():
        if key == "$and":
            if not all(_matches(metadata, item) for item in expected):
                return False
            continue
        if key == "$or":
            if not any(_matches(metadata, item) for item in expected):
                return False
            continue
        actual = metadata.get(key)
        if isinstance(expected, Mapping):
            if "$in" in expected and actual not in expected["$in"]:
                return False
            if "$ne" in expected and actual == expected["$ne"]:
                return False
            if "$eq" in expected and actual != expected["$eq"]:
                return False
            continue
        if actual != expected:
            return False
    return True


class InMemoryVectorStore:
    """Deterministic cosine store used only by tests and local smoke checks."""

    def __init__(self) -> None:
        self._items: dict[str, tuple[list[float], str, dict[str, Any]]] = {}

    def upsert(
        self,
        *,
        ids: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        documents: Sequence[str],
        metadatas: Sequence[Metadata],
    ) -> None:
        if not (len(ids) == len(embeddings) == len(documents) == len(metadatas)):
            raise ValueError("vector batch lengths must match")
        for item_id, embedding, document, metadata in zip(
            ids, embeddings, documents, metadatas, strict=True
        ):
            self._items[item_id] = (list(embedding), document, dict(metadata))

    def query(
        self,
        embedding: Sequence[float],
        *,
        top_k: int,
        where: Mapping[str, Any] | None = None,
    ) -> list[VectorMatch]:
        matches: list[VectorMatch] = []
        for item_id, (vector, document, metadata) in self._items.items():
            if not _matches(metadata, where):
                continue
            distance = 1.0 - _cosine(embedding, vector)
            matches.append(
                VectorMatch(
                    id=item_id,
                    text=document,
                    metadata=metadata,
                    score=round(1.0 - distance, 6),
                    distance=round(distance, 6),
                )
            )
        matches.sort(key=lambda item: item.score, reverse=True)
        return matches[:top_k]

    def delete(self, *, where: Mapping[str, Any]) -> None:
        for item_id in [
            item_id
            for item_id, (_, _, metadata) in self._items.items()
            if _matches(metadata, where)
        ]:
            self._items.pop(item_id, None)

    def count(self) -> int:
        return len(self._items)


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (left_norm * right_norm)


class ChromaVectorStore:
    """Persistent ChromaDB collection with cosine distance."""

    def __init__(self, directory: str, collection: str) -> None:
        try:
            import chromadb  # type: ignore[import-not-found]
            from chromadb.config import Settings  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise AIUnavailable(
                "ChromaDB is not installed; guideline retrieval is unavailable"
            ) from exc

        self._client = chromadb.PersistentClient(
            path=directory,
            settings=Settings(anonymized_telemetry=False, allow_reset=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=collection,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def upsert(
        self,
        *,
        ids: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        documents: Sequence[str],
        metadatas: Sequence[Metadata],
    ) -> None:
        if not (len(ids) == len(embeddings) == len(documents) == len(metadatas)):
            raise ValueError("vector batch lengths must match")
        if not ids:
            return
        self._collection.upsert(
            ids=list(ids),
            embeddings=[list(vector) for vector in embeddings],
            documents=list(documents),
            metadatas=[_safe_metadata(metadata) for metadata in metadatas],
        )

    def query(
        self,
        embedding: Sequence[float],
        *,
        top_k: int,
        where: Mapping[str, Any] | None = None,
    ) -> list[VectorMatch]:
        count = self._collection.count()
        if count == 0:
            return []
        result = self._collection.query(
            query_embeddings=[list(embedding)],
            n_results=min(top_k, count),
            where=dict(where) if where else None,
            include=["documents", "metadatas", "distances"],
        )
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        matches: list[VectorMatch] = []
        for index, item_id in enumerate(ids):
            distance = float(distances[index]) if index < len(distances) else None
            matches.append(
                VectorMatch(
                    id=str(item_id),
                    text=str(documents[index]) if index < len(documents) else "",
                    metadata=dict(metadatas[index] or {}) if index < len(metadatas) else {},
                    score=round(1.0 - distance, 6) if distance is not None else 0.0,
                    distance=distance,
                )
            )
        return matches

    def delete(self, *, where: Mapping[str, Any]) -> None:
        self._collection.delete(where=dict(where))

    def count(self) -> int:
        return int(self._collection.count())


def build_vector_store(config: AIConfig) -> VectorStore:
    if config.vector_store_backend == "memory":
        if not config.allow_hash_embeddings:
            raise AIUnavailable(
                "The in-memory vector store is only permitted for development or tests"
            )
        return InMemoryVectorStore()
    if config.vector_store_backend == "chroma":
        return ChromaVectorStore(config.chroma_directory, config.chroma_collection)
    raise AIUnavailable(f"Unknown vector store backend: {config.vector_store_backend}")


__all__ = [
    "ChromaVectorStore",
    "InMemoryVectorStore",
    "VectorMatch",
    "VectorStore",
    "build_vector_store",
]
