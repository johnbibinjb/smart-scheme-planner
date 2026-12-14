"""Lazy bridge between backend settings and the root ``ai`` library.

``backend/app/__init__.py`` puts the repository root on ``sys.path`` before any
backend module is imported, so this module can import the sibling package
directly.

Providers are built lazily. A missing Gemini key, Sentence Transformers model,
ChromaDB install or Tesseract binary must not stop the API from starting; the
engine reports the capability gap honestly instead of fabricating output.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

from ai.config import AIConfig
from ai.embeddings.base import (
    EmbeddingProvider,
    build_embedding_provider,
)
from ai.errors import AIUnavailable
from ai.llm.gemini import GeminiClient, build_gemini_client
from ai.retrieval.service import RetrievalService
from ai.retrieval.store import VectorStore, build_vector_store
from fastapi import Request

from app.core.config import Settings
from app.core.errors import ServiceUnavailable


def build_ai_config(settings: Settings) -> AIConfig:
    return AIConfig(
        gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model,
        gemini_timeout_seconds=settings.gemini_timeout_seconds,
        gemini_max_retries=settings.gemini_max_retries,
        gemini_max_output_tokens=settings.gemini_max_output_tokens,
        embedding_backend=settings.ai_embedding_backend,
        embedding_model=settings.ai_embedding_model,
        embedding_dimension=settings.ai_embedding_dimension,
        embedding_batch_size=settings.ai_embedding_batch_size,
        chroma_directory=settings.chroma_persist_directory,
        chroma_collection=settings.chroma_collection,
        vector_store_backend=settings.ai_vector_store_backend,
        ocr_enabled=settings.ai_ocr_enabled,
        ocr_languages=settings.ai_ocr_languages,
        tesseract_command=settings.tesseract_command,
        max_pdf_pages=settings.ai_max_pdf_pages,
        max_page_characters=settings.ai_max_page_characters,
        chunk_chars=settings.ai_chunk_chars,
        chunk_overlap_chars=settings.ai_chunk_overlap_chars,
        retrieval_top_k=settings.ai_retrieval_top_k,
        retrieval_min_score=settings.ai_retrieval_min_score,
        allow_hash_embeddings=settings.ai_allow_hash_embeddings,
    )


@dataclass
class AIRuntime:
    """Holds lazily initialised providers for one application instance."""

    config: AIConfig

    def __post_init__(self) -> None:
        self._lock = threading.Lock()
        self._gemini: GeminiClient | None = None
        self._embedder: EmbeddingProvider | None = None
        self._store: VectorStore | None = None
        self._embedder_error: str | None = None
        self._store_error: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> AIRuntime:
        return cls(build_ai_config(settings))

    @property
    def gemini(self) -> GeminiClient:
        with self._lock:
            if self._gemini is None:
                self._gemini = build_gemini_client(self.config)
            return self._gemini

    @property
    def embedder(self) -> EmbeddingProvider:
        with self._lock:
            if self._embedder is None and self._embedder_error is None:
                try:
                    self._embedder = build_embedding_provider(self.config)
                except (AIUnavailable, OSError, ValueError) as exc:
                    self._embedder_error = str(exc)
            if self._embedder is None:
                raise AIUnavailable(
                    self._embedder_error or "Semantic embeddings are unavailable"
                )
            return self._embedder

    @property
    def store(self) -> VectorStore:
        with self._lock:
            if self._store is None and self._store_error is None:
                try:
                    self._store = build_vector_store(self.config)
                except (AIUnavailable, OSError, ValueError) as exc:
                    self._store_error = str(exc)
            if self._store is None:
                raise AIUnavailable(
                    self._store_error or "Guideline vector storage is unavailable"
                )
            return self._store

    def close(self) -> None:
        """Release provider resources during application shutdown."""

        gemini = self._gemini
        if gemini is not None and hasattr(gemini, "close"):
            gemini.close()

    def retrieval_service(self) -> RetrievalService | None:
        """Return retrieval when configured, otherwise ``None`` with a reason."""

        try:
            return RetrievalService(
                embedder=self.embedder, store=self.store, config=self.config
            )
        except AIUnavailable:
            return None

    @property
    def embedding_model_name(self) -> str | None:
        try:
            return self.embedder.name
        except AIUnavailable:
            return None

    def require_indexing(self) -> RetrievalService:
        try:
            return RetrievalService(
                embedder=self.embedder, store=self.store, config=self.config
            )
        except AIUnavailable as exc:
            raise ServiceUnavailable(
                "Guideline indexing is unavailable: the embedding provider or vector "
                "store is not configured",
                code="ai_unavailable",
            ) from exc


def get_ai_runtime(request: Request) -> AIRuntime:
    runtime: AIRuntime | None = getattr(request.app.state, "ai_runtime", None)
    if runtime is None:
        settings: Settings | None = getattr(request.app.state, "settings", None)
        if settings is None:
            raise ServiceUnavailable(
                "The AI layer is not configured", code="ai_not_configured"
            )
        runtime = AIRuntime.from_settings(settings)
        request.app.state.ai_runtime = runtime
    return runtime


__all__ = ["AIRuntime", "build_ai_config", "get_ai_runtime"]
