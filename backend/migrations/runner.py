"""Ordered, reversible SQL migration runner.

Why not Alembic: the Phase 1 schema depends on things autogenerate cannot model
(RLS policies, SECURITY DEFINER helpers, raising triggers, column-level grants).
Those must be written as SQL anyway. This runner keeps SQL files canonical,
records a checksum per migration so an edited migration is detected instead of
silently diverging, and supports ``down`` for the reversibility requirement.

Usage:
    python -m migrations.runner status
    python -m migrations.runner up
    python -m migrations.runner up --to 0003
    python -m migrations.runner down --steps 1
    python -m migrations.runner down --all

Connection string: --database-url, else $DATABASE_URL.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parent
MIGRATION_TABLE = "public.schema_migrations"


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    up_path: Path
    down_path: Path

    @property
    def label(self) -> str:
        return f"{self.version}_{self.name}"


def discover() -> list[Migration]:
    migrations: list[Migration] = []
    for up_path in sorted(MIGRATIONS_DIR.glob("*.up.sql")):
        stem = up_path.name.removesuffix(".up.sql")
        version, _, name = stem.partition("_")
        down_path = MIGRATIONS_DIR / f"{stem}.down.sql"
        if not down_path.exists():
            raise SystemExit(f"missing down migration for {up_path.name}")
        migrations.append(Migration(version, name, up_path, down_path))
    if not migrations:
        raise SystemExit(f"no migrations found in {MIGRATIONS_DIR}")
    return migrations


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        f"""
        create table if not exists {MIGRATION_TABLE} (
            version      text primary key,
            name         text not null,
            checksum     text not null,
            applied_at   timestamptz not null default now(),
            duration_ms  integer not null
        )
        """
    )


def applied(conn: psycopg.Connection) -> dict[str, str]:
    ensure_table(conn)
    rows = conn.execute(f"select version, checksum from {MIGRATION_TABLE}").fetchall()
    return {row[0]: row[1] for row in rows}


def verify_checksums(conn: psycopg.Connection, migrations: list[Migration]) -> None:
    recorded = applied(conn)
    for migration in migrations:
        if migration.version in recorded:
            actual = checksum(migration.up_path)
            if recorded[migration.version] != actual:
                raise SystemExit(
                    f"checksum mismatch for {migration.label}: the migration file was edited "
                    "after being applied. Add a new migration instead of editing history."
                )


def run_sql(conn: psycopg.Connection, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    if not sql.strip():
        raise SystemExit(f"empty migration file: {path}")
    conn.execute(sql)  # psycopg3 executes multi-statement strings


def up(conn: psycopg.Connection, migrations: list[Migration], *, to: str | None = None) -> int:
    verify_checksums(conn, migrations)
    done = applied(conn)
    count = 0
    for migration in migrations:
        if migration.version in done:
            continue
        if to and migration.version > to:
            break
        started = time.perf_counter()
        with conn.transaction():
            run_sql(conn, migration.up_path)
            duration = int((time.perf_counter() - started) * 1000)
            conn.execute(
                f"insert into {MIGRATION_TABLE} (version, name, checksum, duration_ms) "
                "values (%s, %s, %s, %s)",
                (migration.version, migration.name, checksum(migration.up_path), duration),
            )
        print(f"applied  {migration.label} ({duration} ms)")
        count += 1
    if count == 0:
        print("nothing to apply — schema is up to date")
    return count


def down(conn: psycopg.Connection, migrations: list[Migration], *, steps: int | None, all_: bool) -> int:
    recorded = applied(conn)
    pending = [m for m in reversed(migrations) if m.version in recorded]
    if not pending:
        print("nothing to roll back")
        return 0
    targets = pending if all_ else pending[: steps or 1]
    for migration in targets:
        started = time.perf_counter()
        with conn.transaction():
            run_sql(conn, migration.down_path)
            conn.execute(f"delete from {MIGRATION_TABLE} where version = %s", (migration.version,))
        duration = int((time.perf_counter() - started) * 1000)
        print(f"reverted {migration.label} ({duration} ms)")
    return len(targets)


def status(conn: psycopg.Connection, migrations: list[Migration]) -> None:
    recorded = applied(conn)
    for migration in migrations:
        state = "applied" if migration.version in recorded else "pending"
        print(f"{migration.label:<40} {state}")
    print(f"\n{len(recorded)}/{len(migrations)} migrations applied")


def connect(url: str) -> psycopg.Connection:
    return psycopg.connect(url, autocommit=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["up", "down", "status"])
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", ""))
    parser.add_argument("--to", default=None, help="stop after this version, e.g. 0003")
    parser.add_argument("--steps", type=int, default=1)
    parser.add_argument("--all", action="store_true", dest="all_")
    args = parser.parse_args(argv)

    if not args.database_url:
        parser.error("--database-url or $DATABASE_URL is required")

    migrations = discover()
    with connect(args.database_url) as conn:
        if args.command == "up":
            up(conn, migrations, to=args.to)
        elif args.command == "down":
            down(conn, migrations, steps=args.steps, all_=args.all_)
        else:
            status(conn, migrations)
    return 0


if __name__ == "__main__":
    sys.exit(main())
