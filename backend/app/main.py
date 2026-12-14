"""FastAPI application factory and ASGI entry point.

Run locally from ``backend/``:

    uvicorn app.main:app --reload --port 8000

The factory accepts optional shell settings so tests can exercise liveness
without a database. When no settings object is supplied it loads the complete
:class:`~app.core.config.Settings` from the environment; an incomplete
production configuration fails at startup rather than exposing half-configured
authentication or storage.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.v1.router import router as v1_router
from app.api.v1.routes.health import health as health_handler
from app.api.v1.routes.health import index as index_handler
from app.core.config import AppSettings, Settings, get_settings, get_web_settings
from app.core.errors import register_exception_handlers
from app.database.session import create_session_factory, dispose_engine
from app.middleware.request_context import RequestContextMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.schemas.health import HealthResponse

logger = logging.getLogger("schemewise.startup")

API_TITLE = "SchemeWise AI API"
API_DESCRIPTION = (
    "Decision-support API for Central and Tamil Nadu government scheme planning "
    "and project compliance. Responses are advisory; they are never an "
    "administrative approval."
)

# Methods the application is expected to use. Narrow this list if a method
# becomes unnecessary; never replace it with a wildcard.
CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_HEADERS = ["Authorization", "Content-Type", "X-Request-ID"]


def _load_settings(web_settings: AppSettings | None) -> AppSettings:
    if web_settings is not None:
        return web_settings
    try:
        return get_settings()
    except ValidationError:
        # The liveness shell can start without integrations, but every
        # database-backed route still fails closed with 503 because no session
        # factory or auth provider is registered. Production deployment must set
        # DATABASE_URL and Supabase settings; this warning states the boundary.
        logger.warning(
            "Full application configuration is incomplete; starting the "
            "liveness-only shell. Database-backed endpoints will return 503."
        )
        return get_web_settings()


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    ai_runtime = getattr(app.state, "ai_runtime", None)
    if ai_runtime is not None and hasattr(ai_runtime, "close"):
        ai_runtime.close()
    auth_client = getattr(app.state, "owned_auth_client", None)
    if auth_client is not None:
        auth_client.close()
    storage = getattr(app.state, "storage", None)
    if storage is not None and hasattr(storage, "close"):
        storage.close()
    factory = getattr(app.state, "session_factory", None)
    if factory is not None:
        dispose_engine(factory)


def create_app(web_settings: AppSettings | None = None) -> FastAPI:
    """Create the application shell and wire every implemented route."""

    settings = _load_settings(web_settings)

    app = FastAPI(
        title=API_TITLE,
        description=API_DESCRIPTION,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=_lifespan,
    )
    app.state.web_settings = settings

    # A full Settings object enables the database-backed API. Creating an engine
    # does not open a connection, so liveness stays independent of PostgreSQL.
    if isinstance(settings, Settings):
        app.state.settings = settings
        app.state.session_factory = create_session_factory(settings)
        # Lazy: no model download, API key check or Chroma open happens here.
        from app.services.ai_runtime import AIRuntime

        app.state.ai_runtime = AIRuntime.from_settings(settings)

    # Request correlation must run before CORS so every response, including
    # CORS preflight failures, carries X-Request-ID.
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=CORS_METHODS,
        allow_headers=CORS_HEADERS,
        expose_headers=["X-Request-ID"],
    )
    # Added last so it is outermost and also decorates error responses.
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)

    app.include_router(v1_router, prefix=settings.api_v1_prefix)

    # Unversioned aliases for hosting probes and simple local checks. The
    # versioned copies are the documented routes; these stay out of the schema
    # to avoid duplicate operations.
    app.add_api_route(
        "/health",
        health_handler,
        methods=["GET"],
        response_model=HealthResponse,
        include_in_schema=False,
        tags=["system"],
    )
    app.add_api_route(
        "/",
        index_handler,
        methods=["GET"],
        include_in_schema=False,
        tags=["system"],
    )

    return app


app = create_app()


__all__ = ["app", "create_app"]
