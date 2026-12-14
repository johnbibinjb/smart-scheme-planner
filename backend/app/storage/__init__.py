"""Storage selection and FastAPI dependency."""

from __future__ import annotations

from fastapi import Request

from app.core.config import Settings
from app.core.errors import ServiceUnavailable
from app.storage.base import ObjectStorage
from app.storage.local import LocalStorage
from app.storage.supabase import SupabaseStorage


def build_storage(settings: Settings) -> ObjectStorage:
    if settings.storage_backend == "local":
        if settings.app_env == "production":
            raise ServiceUnavailable(
                "Local document storage is not permitted in production",
                code="storage_not_configured",
            )
        return LocalStorage(settings.local_storage_path)
    try:
        return SupabaseStorage(settings)
    except Exception as exc:
        raise ServiceUnavailable(
            "Supabase Storage is not configured", code="storage_not_configured"
        ) from exc


def get_storage(request: Request) -> ObjectStorage:
    injected = getattr(request.app.state, "storage", None)
    if injected is not None:
        return injected
    settings: Settings | None = getattr(request.app.state, "settings", None)
    if settings is None:
        raise ServiceUnavailable(
            "Document storage is not configured", code="storage_not_configured"
        )
    storage = build_storage(settings)
    request.app.state.storage = storage
    return storage
