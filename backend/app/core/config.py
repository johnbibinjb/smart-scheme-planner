"""Typed application configuration.

Secrets are read from the environment only. The default environment is
``production`` so that a missing ``APP_ENV`` can never silently enable
development behaviour (synthetic data visibility, local auth).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Environment = "production"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = ""
    frontend_origin: str = "http://localhost:5173"

    database_url: str = Field(default="")
    test_database_url: str = Field(default="")

    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_jwks_url: str = Field(default="")
    supabase_service_role_key: str = Field(default="")

    chroma_persist_directory: str = "./data/chroma"
    max_upload_bytes: int = 26_214_400

    @field_validator("database_url")
    @classmethod
    def _require_database_url(cls, value: str) -> str:
        if not value:
            raise ValueError(
                "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
                "and provide a connection string."
            )
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
