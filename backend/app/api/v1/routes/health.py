"""Liveness endpoint and API index.

Liveness deliberately does not verify the database: a liveness probe must not
fail because a downstream dependency is unavailable. Database-backed readiness
is exercised by the authenticated API routes instead.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.config import AppSettings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["system"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="API liveness",
    description="Returns the API service identity and configured environment.",
)
def health(request: Request) -> HealthResponse:
    settings: AppSettings = request.app.state.web_settings
    return HealthResponse(
        service=settings.service_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


@router.get(
    "/",
    summary="API index",
    description="Lists the top-level version 1 resources. No configuration or secrets are exposed.",
)
def index(request: Request) -> dict[str, object]:
    settings: AppSettings = request.app.state.web_settings
    prefix = settings.api_v1_prefix
    return {
        "service": settings.service_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "resources": {
            "health": f"{prefix}/health",
            "docs": "/docs",
            "auth": f"{prefix}/auth",
            "projects": f"{prefix}/projects",
            "schemes": f"{prefix}/schemes",
            "documents": f"{prefix}/projects/{{project_id}}/documents",
            "planning": f"{prefix}/planning",
            "compliance": f"{prefix}/compliance",
        },
    }
