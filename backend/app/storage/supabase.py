"""Supabase Storage REST client (server-side service role only)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.storage.base import StorageError


class SupabaseStorage:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise StorageError("Supabase Storage is not configured")
        self._base_url = settings.supabase_url
        self._bucket = settings.supabase_storage_bucket
        self._client = httpx.Client(
            base_url=settings.supabase_url,
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key,
            },
            timeout=settings.auth_timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _object_path(self, key: str) -> str:
        return f"/storage/v1/object/{quote(self._bucket, safe='')}/{quote(key, safe='/')}"

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            response = self._client.post(
                self._object_path(key),
                content=data,
                headers={"Content-Type": content_type, "x-upsert": "false"},
            )
        except httpx.HTTPError as exc:
            raise StorageError("Supabase Storage upload failed") from exc
        if response.status_code not in (200, 201):
            raise StorageError("Supabase Storage rejected the upload")

    def delete(self, key: str) -> None:
        try:
            response = self._client.delete(self._object_path(key))
        except httpx.HTTPError as exc:
            raise StorageError("Supabase Storage delete failed") from exc
        if response.status_code not in (200, 204, 404):
            raise StorageError("Supabase Storage rejected the delete")

    def signed_url(self, key: str, expires_in: int) -> str | None:
        try:
            response = self._client.post(
                f"/storage/v1/object/sign/{quote(self._bucket, safe='')}/"
                f"{quote(key, safe='/')}",
                json={"expiresIn": expires_in},
            )
        except httpx.HTTPError as exc:
            raise StorageError("Supabase Storage signing failed") from exc
        if response.status_code != 200:
            raise StorageError("Supabase Storage could not sign the object")
        payload = response.json()
        signed = payload.get("signedURL") or payload.get("signedUrl")
        if not signed:
            raise StorageError("Supabase Storage returned no signed URL")
        if str(signed).startswith("http"):
            return str(signed)
        return f"{self._base_url}{signed}"

    def read(self, key: str) -> bytes:
        # The API redirects to a signed URL instead of proxying object bytes.
        raise StorageError("direct reads are not available for Supabase Storage")
