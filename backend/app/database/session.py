"""SQLAlchemy engine/session management with request-scoped RLS identity."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.database.engine import GUC_ENV, GUC_ROLE_CODES, GUC_USER_ID, GUC_WRITE_CONTEXT


def normalise_database_url(url: str) -> str:
    """Force the psycopg 3 dialect.

    A plain ``postgresql://`` URL makes SQLAlchemy look for psycopg2, which this
    project does not install. Supabase and Render both hand out plain URLs.
    """

    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def build_runtime_engine(settings: Settings | None = None) -> Engine:
    settings = settings or get_settings()
    return create_engine(
        normalise_database_url(settings.database_url),
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=1800,
        future=True,
    )


def create_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    engine = build_runtime_engine(settings)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def set_session_identity(
    session: Session,
    *,
    user_id: str,
    role_codes: Sequence[str] = (),
    app_env: str = "production",
    write_context: str = "request",
) -> None:
    """Set transaction-local identity before any RLS-protected query."""

    session.execute(
        text("select set_config(:key, :value, true)"),
        [
            {"key": GUC_USER_ID, "value": user_id},
            {"key": GUC_ROLE_CODES, "value": ",".join(role_codes)},
            {"key": GUC_ENV, "value": app_env},
            {"key": GUC_WRITE_CONTEXT, "value": write_context},
        ],
    )


def session_identity(session: Session) -> dict[str, Any]:
    row = session.execute(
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


@contextmanager
def evaluator_write_context(session: Session) -> Iterator[None]:
    """Temporarily use the database's evaluator write context.

    RLS allows planning and assessment rows to be written only in this context.
    The GUC is transaction-local, so the original request context is restored
    before the surrounding request commits.
    """

    session.execute(
        text("select set_config(:key, :value, true)"),
        {"key": GUC_WRITE_CONTEXT, "value": "evaluator"},
    )
    try:
        yield
    finally:
        session.execute(
            text("select set_config(:key, :value, true)"),
            {"key": GUC_WRITE_CONTEXT, "value": "request"},
        )


def dispose_engine(factory: sessionmaker[Session]) -> None:
    bind = factory.kw.get("bind")
    if isinstance(bind, Engine):
        bind.dispose()
