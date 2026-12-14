"""Embedding adapters.

Production uses a pinned Sentence Transformers model. Tests and offline
development may use a deterministic hash embedding only when explicitly enabled
by configuration; it is never a silent production fallback.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from ai.config import AIConfig
from ai.errors import AIUnavailable

TOKEN = re.compile(r"[a-z0-9]+")


@runtime_checkable
class EmbeddingProvider(Protocol):
    name: str
    dimension: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class HashEmbeddingProvider:
    """Deterministic hashed bag-of-words embedding for tests and offline demos.

    It is fast, dependency-free and reproducible, but it is **not** a semantic
    model. Production must use :class:`SentenceTransformerEmbeddingProvider`.
    """

    name = "hash-embedding-v1"

    def __init__(self, dimension: int = 384) -> None:
        if dimension < 16:
            raise ValueError("embedding dimension must be at least 16")
        self.dimension = dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for token in TOKEN.findall((text or "").lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [round(value / norm, 6) for value in vector]


class SentenceTransformerEmbeddingProvider:
    """Lazy adapter around a pinned Hugging Face Sentence Transformers model."""

    def __init__(self, model_name: str, dimension: int = 384) -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise AIUnavailable(
                "sentence-transformers is not installed; semantic embeddings are unavailable"
            ) from exc
        self.name = model_name
        self.dimension = dimension
        self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts), normalize_embeddings=True, show_progress_bar=False
        )
        return [list(map(float, vector)) for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def build_embedding_provider(config: AIConfig) -> EmbeddingProvider:
    if config.embedding_backend == "hash":
        if not config.allow_hash_embeddings:
            raise AIUnavailable(
                "Hash embeddings are disabled. Set AI_ALLOW_HASH_EMBEDDINGS=true only "
                "for development or tests."
            )
        return HashEmbeddingProvider(config.embedding_dimension)
    if config.embedding_backend == "sentence_transformers":
        return SentenceTransformerEmbeddingProvider(
            config.embedding_model, config.embedding_dimension
        )
    raise AIUnavailable(f"Unknown embedding backend: {config.embedding_backend}")


__all__ = [
    "EmbeddingProvider",
    "HashEmbeddingProvider",
    "SentenceTransformerEmbeddingProvider",
    "build_embedding_provider",
]
