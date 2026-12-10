"""Run development seed files. Refuses to run in production.

Usage:
    APP_ENV=development python -m migrations.seed --database-url ...
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg

SEED_DIR = Path(__file__).resolve().parent / "seeds"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply development seeds")
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", ""))
    parser.add_argument(
        "--env",
        default=os.environ.get("APP_ENV", "production"),
        choices=["development", "test", "production"],
    )
    args = parser.parse_args(argv)

    if args.env == "production":
        print("refusing to seed: APP_ENV is production. Use synthetic data only (AGENTS.md section 2.10).")
        return 2
    if not args.database_url:
        parser.error("--database-url or $DATABASE_URL is required")

    files = sorted(SEED_DIR.glob("*.sql"))
    if not files:
        print(f"no seed files in {SEED_DIR}")
        return 0

    with psycopg.connect(args.database_url, autocommit=True) as conn:
        for path in files:
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
            print(f"seeded {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
