"""Runtime configuration for the AI layer.

Credentials are read from the environment by the backend and passed in as an
immutable value object. Nothing here reads or writes secret files.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class AIConfig:
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 2
    gemini_max_output_tokens: int = 8192

    embedding_backend: str = "sentence_transformers"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    embedding_batch_size: int = 32

    chroma_directory: str = "./data/chroma"
    chroma_collection: str = "guideline_chunks"
    vector_store_backend: str = "chroma"

    ocr_enabled: bool = True
    ocr_languages: str = "eng"
    tesseract_command: str = "tesseract"
    max_pdf_pages: int = 300
    max_page_characters: int = 40_000

    chunk_chars: int = 1_600
    chunk_overlap_chars: int = 180
    retrieval_top_k: int = 6
    # A zero or negative score means the embeddings are orthogonal: the passage
    # is not evidence for the query. Keep the floor configurable because a safe
    # higher value depends on the pinned model and must be calibrated.
    retrieval_min_score: float = 0.0

    allow_hash_embeddings: bool = False

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def semantic_search_configured(self) -> bool:
        return self.embedding_backend in {"sentence_transformers", "hash"}

    def with_overrides(self, **values: object) -> AIConfig:
        return replace(self, **values)  # type: ignore[arg-type]

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> AIConfig:
        env = environ or dict(os.environ)

        def text(name: str, default: str) -> str:
            value = env.get(name)
            return value if value is not None and value.strip() else default

        def number(name: str, default: float, cast=float):
            raw = env.get(name)
            if raw is None or not raw.strip():
                return default
            try:
                return cast(raw)
            except ValueError:
                return default

        def flag(name: str, default: bool) -> bool:
            raw = env.get(name)
            if raw is None:
                return default
            return raw.strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            gemini_api_key=text("GEMINI_API_KEY", ""),
            gemini_model=text("GEMINI_MODEL", "gemini-2.5-flash"),
            gemini_timeout_seconds=number("GEMINI_TIMEOUT_SECONDS", 30.0),
            gemini_max_retries=number("GEMINI_MAX_RETRIES", 2, int),
            gemini_max_output_tokens=number("GEMINI_MAX_OUTPUT_TOKENS", 8192, int),
            embedding_backend=text("AI_EMBEDDING_BACKEND", "sentence_transformers"),
            embedding_model=text(
                "AI_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
            ),
            embedding_dimension=number("AI_EMBEDDING_DIMENSION", 384, int),
            embedding_batch_size=number("AI_EMBEDDING_BATCH_SIZE", 32, int),
            chroma_directory=text("CHROMA_PERSIST_DIRECTORY", "./data/chroma"),
            chroma_collection=text("CHROMA_COLLECTION", "guideline_chunks"),
            vector_store_backend=text("AI_VECTOR_STORE_BACKEND", "chroma"),
            ocr_enabled=flag("AI_OCR_ENABLED", True),
            ocr_languages=text("AI_OCR_LANGUAGES", "eng"),
            tesseract_command=text("TESSERACT_COMMAND", "tesseract"),
            max_pdf_pages=number("AI_MAX_PDF_PAGES", 300, int),
            max_page_characters=number("AI_MAX_PAGE_CHARACTERS", 40_000, int),
            chunk_chars=number("AI_CHUNK_CHARS", 1_600, int),
            chunk_overlap_chars=number("AI_CHUNK_OVERLAP_CHARS", 180, int),
            retrieval_top_k=number("AI_RETRIEVAL_TOP_K", 6, int),
            retrieval_min_score=number("AI_RETRIEVAL_MIN_SCORE", 0.0),
            allow_hash_embeddings=flag("AI_ALLOW_HASH_EMBEDDINGS", False),
        )


__all__ = ["AIConfig"]
