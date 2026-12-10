"""CLI: verify the configured database before doing anything else.

Usage:
    python -m app.database.healthcheck
"""

from __future__ import annotations

import json
import sys

from app.database.engine import check_database_connection


def main() -> int:
    try:
        result = check_database_connection()
    except Exception as exc:  # noqa: BLE001 - CLI boundary must report, not raise
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, indent=2))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
