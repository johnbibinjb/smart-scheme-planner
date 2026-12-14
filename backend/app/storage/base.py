"""Private document storage contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class StorageError(Exception):
    """A safe-to-log storage failure; messages never include credentials."""


class ObjectStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def delete(self, key: str) -> None: ...

    def signed_url(self, key: str, expires_in: int) -> str | None: ...

    def read(self, key: str) -> bytes: ...


@dataclass(frozen=True)
class DocumentContent:
    kind: str  # "file" or "redirect"
    media_type: str
    filename: str
    data: bytes | None = None
    url: str | None = None
