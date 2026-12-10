"""Start a local PostgreSQL for development and print its connection URL.

Local only. Production uses Supabase PostgreSQL; this script exists so the
schema and RLS policies can be tested without a cloud project.

Usage:
    python scripts/dev_db.py                # start and print URL
    python scripts/dev_db.py --create-db    # also create schemewise_dev
    python scripts/dev_db.py --stop         # stop the local server

Run it from the repository root with the backend virtualenv interpreter.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
# Keep the cluster off the synced project folder: PostgreSQL and OneDrive fight
# over file locks (see docs/deployment/local-development.md).
DEFAULT_ROOT = Path(
    os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")
) / "SchemeWise"
DATA_DIR = DEFAULT_ROOT / "pgdata"
DATABASE = "schemewise_dev"


def _stop(pgserver, data_dir: Path) -> int:
    """Stop the local server without touching its data.

    ``cleanup_mode='stop'`` runs ``pg_ctl -w stop``. ``'delete'`` would remove
    the cluster directory, so it is never used here, and the default ``None``
    makes ``cleanup()`` a no-op (it only stops when the *last* handle closes).
    """

    handle = pgserver.get_server(data_dir, cleanup_mode="stop")
    uri = handle.get_uri()
    handle.cleanup()

    try:
        psycopg.connect(uri, connect_timeout=2).close()
    except psycopg.OperationalError:
        print("local PostgreSQL stopped")
        return 0

    print(
        "could not stop local PostgreSQL: another process still holds a handle "
        "(an open backend, test run, or psql session). Stop that first.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--database", default=DATABASE)
    parser.add_argument("--create-db", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args(argv)

    try:
        import pgserver
    except ImportError:
        print(
            "pgserver is not installed. It is a development-only dependency:\n"
            "  pip install -r backend/requirements-dev.txt",
            file=sys.stderr,
        )
        return 2

    data_dir = Path(args.data_dir)
    data_dir.parent.mkdir(parents=True, exist_ok=True)

    if args.stop:
        return _stop(pgserver, data_dir)

    # cleanup_mode=None: keep the server running after this script exits, so the
    # printed URL remains usable by the backend and by psql.
    server = pgserver.get_server(data_dir, cleanup_mode=None)

    base = server.get_uri()
    url = base.rsplit("/", 1)[0] + "/" + args.database

    if args.create_db:
        with psycopg.connect(base, autocommit=True) as conn:
            exists = conn.execute(
                "select 1 from pg_database where datname = %s", (args.database,)
            ).fetchone()
            if not exists:
                conn.execute(f'create database "{args.database}"')
                print(f"created database {args.database}")

    print(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
