"""Version 1 API router composition.

Feature routers are added here as they are implemented. Keeping composition in
one module prevents individual feature files from inventing their own prefixes.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes import (
    auth,
    compliance,
    documents,
    guidelines,
    health,
    planning,
    projects,
    reference,
    schemes,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(reference.router)
router.include_router(projects.router)
router.include_router(schemes.router)
router.include_router(documents.router)
router.include_router(guidelines.router)
router.include_router(planning.router)
router.include_router(compliance.router)
