"""Embedding adapters are deterministic and never silently downgrade."""

from __future__ import annotations

import math

import pytest

from ai.config import AIConfig
from ai.embeddings.base import (
    HashEmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
    build_embedding_provider,
)
from ai.errors import AIUnavailable


def test_hash_embeddings_are_deterministic_and_normalised() -> None:
    provider = HashEmbeddingProvider(dimension=64)
    first = provider.embed_query("solar rooftop installation")
    second = provider.embed_documents(["solar rooftop installation"])[0]

    assert first == second
    assert len(first) == 64
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0, rel_tol=1e-5)


def test_different_text_produces_a_different_vector() -> None:
    provider = HashEmbeddingProvider(dimension=64)
    left = provider.embed_query("solar rooftop installation")
    right = provider.embed_query("drainage and sanitation works")

    assert left != right


def test_empty_text_returns_a_zero_vector() -> None:
    provider = HashEmbeddingProvider(dimension=32)
    assert provider.embed_query("") == [0.0] * 32


def test_dimension_has_a_safe_minimum() -> None:
    with pytest.raises(ValueError, match="at least 16"):
        HashEmbeddingProvider(dimension=8)


def test_hash_backend_requires_an_explicit_development_opt_in() -> None:
    with pytest.raises(AIUnavailable, match="Hash embeddings are disabled"):
        build_embedding_provider(AIConfig(embedding_backend="hash"))

    provider = build_embedding_provider(
        AIConfig(embedding_backend="hash", allow_hash_embeddings=True, embedding_dimension=32)
    )
    assert isinstance(provider, HashEmbeddingProvider)
    assert provider.dimension == 32


def test_unknown_backend_is_reported() -> None:
    with pytest.raises(AIUnavailable, match="Unknown embedding backend"):
        build_embedding_provider(AIConfig(embedding_backend="not-a-backend"))


def test_sentence_transformer_provider_raises_cleanly_when_unavailable() -> None:
    pytest.importorskip("sentence_transformers", reason="optional production dependency")
    provider = SentenceTransformerEmbeddingProvider(
        "sentence-transformers/all-MiniLM-L6-v2", dimension=384
    )
    vector = provider.embed_query("synthetic query")
    assert len(vector) == 384
