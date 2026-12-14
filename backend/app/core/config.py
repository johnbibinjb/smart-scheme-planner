"""Typed application configuration.

Secrets are read from the environment only. The default environment is
``production`` so that a missing ``APP_ENV`` can never silently enable
development behaviour (synthetic data visibility, local auth).

Two settings types exist deliberately:

* :class:`AppSettings` covers the web shell and does **not** require a database.
  This lets the liveness endpoint start before PostgreSQL/Supabase is reachable.
* :class:`Settings` extends it with database and integration configuration and
  still fails closed when ``DATABASE_URL`` is missing, preserving the Phase 1
  database contract and its tests.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]
StorageBackend = Literal["supabase", "local"]


class AppSettings(BaseSettings):
    """Configuration needed to boot the API shell."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Environment = "production"
    api_v1_prefix: str = "/api/v1"
    # Both loopback spellings are separate browser origins. Vite may serve on
    # either, so allow both by default; production overrides this explicitly.
    frontend_origin: str = "http://localhost:5173,http://127.0.0.1:5173"
    service_name: str = "schemewise-api"
    app_version: str = "0.1.0"

    @field_validator("api_v1_prefix")
    @classmethod
    def _valid_api_prefix(cls, value: str) -> str:
        prefix = value.strip()
        if not prefix.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")
        return prefix.rstrip("/") or "/api/v1"

    @field_validator("frontend_origin")
    @classmethod
    def _no_wildcard_origin(cls, value: str) -> str:
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if not origins:
            raise ValueError("FRONTEND_ORIGIN must contain at least one origin")
        if "*" in origins:
            raise ValueError("FRONTEND_ORIGIN must not contain a wildcard origin")
        return ",".join(origins)

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.frontend_origin.split(",") if item.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


class Settings(AppSettings):
    """Full application configuration, including database and integrations.

    Configuration fails closed. Production cannot enable the local auth
    fallback or local document storage, because both would weaken the approved
    security posture (ADR-0001 and AGENTS.md section 7).
    """

    database_url: str = Field(default="")
    test_database_url: str = Field(default="")

    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_jwks_url: str = Field(default="")
    supabase_service_role_key: str = Field(default="")
    supabase_storage_bucket: str = "project-documents"

    jwt_audience: str = "authenticated"
    auth_timeout_seconds: float = 10.0
    allow_local_auth: bool = False

    storage_backend: StorageBackend = "supabase"
    local_storage_path: str = "./data/documents"
    signed_url_ttl_seconds: int = 900

    # --- Phase 4 AI layer ------------------------------------------------
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 2
    gemini_max_output_tokens: int = 8192
    ai_embedding_backend: Literal["sentence_transformers", "hash"] = (
        "sentence_transformers"
    )
    ai_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ai_embedding_dimension: int = 384
    ai_embedding_batch_size: int = 32
    ai_vector_store_backend: Literal["chroma", "memory"] = "chroma"
    ai_allow_hash_embeddings: bool = False
    chroma_persist_directory: str = "./data/chroma"
    chroma_collection: str = "guideline_chunks"
    ai_ocr_enabled: bool = True
    ai_ocr_languages: str = "eng"
    tesseract_command: str = "tesseract"
    ai_max_pdf_pages: int = 300
    ai_max_page_characters: int = 40_000
    ai_chunk_chars: int = 1_600
    ai_chunk_overlap_chars: int = 180
    ai_retrieval_top_k: int = 6
    ai_retrieval_min_score: float = 0.0

    max_upload_bytes: int = 26_214_400

    # The database enforces this ceiling on project_documents.size_bytes.
    database_max_upload_bytes: int = 26_214_400

    @field_validator("database_url")
    @classmethod
    def _require_database_url(cls, value: str) -> str:
        if not value:
            raise ValueError(
                "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
                "and provide a connection string."
            )
        return value

    @field_validator("supabase_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @field_validator("supabase_jwks_url")
    @classmethod
    def _derive_jwks_url(cls, value: str, info) -> str:
        if value:
            return value.rstrip("/")
        supabase_url = info.data.get("supabase_url", "")
        if supabase_url:
            return f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        return ""

    @field_validator("max_upload_bytes")
    @classmethod
    def _positive_upload_limit(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("MAX_UPLOAD_BYTES must be positive")
        return value

    @field_validator("signed_url_ttl_seconds")
    @classmethod
    def _signed_url_ttl(cls, value: int) -> int:
        if not 60 <= value <= 3600:
            raise ValueError("SIGNED_URL_TTL_SECONDS must be between 60 and 3600")
        return value

    @model_validator(mode="after")
    def _fail_closed_in_production(self) -> Settings:
        if self.max_upload_bytes > self.database_max_upload_bytes:
            raise ValueError(
                "MAX_UPLOAD_BYTES exceeds the database limit of "
                f"{self.database_max_upload_bytes} bytes"
            )
        if self.app_env == "production":
            if self.allow_local_auth:
                raise ValueError("ALLOW_LOCAL_AUTH must not be enabled in production")
            if self.storage_backend == "local":
                raise ValueError("STORAGE_BACKEND=local is not permitted in production")
            if self.ai_embedding_backend != "sentence_transformers":
                raise ValueError(
                    "AI_EMBEDDING_BACKEND must be sentence_transformers in production"
                )
            if self.ai_allow_hash_embeddings:
                raise ValueError(
                    "AI_ALLOW_HASH_EMBEDDINGS must not be enabled in production"
                )
            if self.ai_vector_store_backend != "chroma":
                raise ValueError(
                    "AI_VECTOR_STORE_BACKEND must be chroma in production"
                )
        return self

    @property
    def issuer(self) -> str:
        """The Supabase Auth issuer expected in a verified access token."""

        return f"{self.supabase_url}/auth/v1" if self.supabase_url else ""

    @property
    def auth_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key and self.supabase_jwks_url)


@lru_cache
def get_web_settings() -> AppSettings:
    """Settings for the web shell; safe to load before the database exists."""

    return AppSettings()  # type: ignore[call-arg]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
