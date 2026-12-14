"""Database engine and request-scoped identity propagation.

Design rules enforced here (see docs/architecture/adr/0001-auth-and-rls.md and
docs/database/rls.md):

* Identity is injected with ``select set_config(key, value, true)`` — i.e.
  transaction-scoped (``SET LOCAL`` semantics). Values are bound parameters,
  never string-formatted into SQL. ``SET LOCAL x = $1`` is not valid PostgreSQL.
* A session that never sets ``app.user_id`` must read zero rows, so every policy
  fails closed.
* ``app.env`` and ``app.write_context`` exist so the database can distinguish a
  development session and an evaluator write from an ordinary officer request.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import Connection

from app.core.config import Settings, get_settings

# Session variables understood by the RLS helper functions.
GUC_USER_ID = "app.user_id"
GUC_ROLE_CODES = "app.role_codes"
GUC_ENV = "app.env"
GUC_WRITE_CONTEXT = "app.write_context"


def build_engine(settings: Settings | None = None) -> Engine:
    """Create the runtime engine.

    The connection string must belong to a role that is a member of ``sw_app``
    and has no BYPASSRLS attribute. Pool defaults are deliberate: a small pool,
    pre-ping enabled, and no autocommit (RLS identity is transaction-scoped).
    """

    settings = settings or get_settings()
    # Imported lazily to keep the Phase 1 module import-light and avoid a cycle
    # with session.py, which also uses these GUC names.
    from app.database.session import normalise_database_url

    return create_engine(
        normalise_database_url(settings.database_url),
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        future=True,
    )


@contextmanager
def session_connection(engine: Engine) -> Iterator[Connection]:
    """A connection inside a transaction, committed on success."""

    with engine.begin() as connection:
        yield connection


def apply_request_identity(
    connection: Connection,
    *,
    user_id: str,
    role_codes: Sequence[str] = (),
    app_env: str = "production",
    write_context: str = "request",
) -> None:
    """Set the transaction-scoped identity consumed by the RLS policies.

    ``write_context`` must be ``"evaluator"`` only from the deterministic rule
    evaluator / planning engine path; the database refuses ``check_results``
    writes for any other context.
    """

    connection.execute(
        text("select set_config(:key, :value, true)"),
        [
            {"key": GUC_USER_ID, "value": user_id},
            {"key": GUC_ROLE_CODES, "value": ",".join(role_codes)},
            {"key": GUC_ENV, "value": app_env},
            {"key": GUC_WRITE_CONTEXT, "value": write_context},
        ],
    )


def current_identity(connection: Connection) -> dict[str, Any]:
    """Read back the identity the database currently sees. Used by tests."""

    row = connection.execute(
        text(
            "select app.current_user_id() as user_id, "
            "       app.has_role('admin') as is_admin, "
            "       app.env() as env, "
            "       app.write_context() as write_context"
        )
    ).one()
    return {
        "user_id": str(row.user_id) if row.user_id else None,
        "is_admin": row.is_admin,
        "env": row.env,
        "write_context": row.write_context,
    }


def check_database_connection(settings: Settings | None = None) -> dict[str, Any]:
    """Phase 1 deliverable: prove the configured database is reachable and shaped."""

    settings = settings or get_settings()
    engine = build_engine(settings)
    with engine.begin() as connection:
        row = connection.execute(
            text(
                """
                select current_database()                        as database,
                       current_user                              as db_user,
                       (select setting from pg_settings
                         where name = 'server_version')          as server_version,
                       (select count(*) from information_schema.tables
                         where table_schema = 'public'
                           and table_type = 'BASE TABLE')        as public_tables,
                       to_regclass('public.schema_migrations') is not null as has_migrations,
                       to_regprocedure('app.current_user_id()') is not null as has_rls_helpers
                """
            )
        ).one()
        migrations = 0
        if row.has_migrations:
            migrations = connection.execute(
                text("select count(*) from public.schema_migrations")
            ).scalar_one()

    engine.dispose()
    return {
        "database": row.database,
        "db_user": row.db_user,
        "server_version": row.server_version,
        "public_tables": row.public_tables,
        "migrations_applied": migrations,
        "rls_helpers_present": row.has_rls_helpers,
    }
