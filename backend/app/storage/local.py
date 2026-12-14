"""Local private storage for development and tests only."""

from __future__ import annotations

import re
from pathlib import Path

from app.storage.base import StorageError

SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/_.-]{0,255}$")


class LocalStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        if not SAFE_KEY.fullmatch(key) or ".." in key.split("/") or key.startswith("/"):
            raise StorageError("invalid storage key")
        path = (self.root / key).resolve()
        if self.root not in path.parents:
            raise StorageError("storage key escapes the private root")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as handle:
                handle.write(data)
        except FileExistsError as exc:
            raise StorageError("storage object already exists") from exc
        except OSError as exc:
            raise StorageError("could not write the stored object") from exc

    def delete(self, key: str) -> None:
        path = self._resolve(key)
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise StorageError("could not delete the stored object") from exc

    def signed_url(self, key: str, expires_in: int) -> str | None:
        # The authenticated content endpoint is the access path for local
        # storage. No filesystem path is ever returned to a client.
        return None

    def read(self, key: str) -> bytes:
        path = self._resolve(key)
        try:
            return path.read_bytes()
        except OSError as exc:
            raise StorageError("could not read the stored object") from exc
