"""Guideline knowledge-base indexing.

Only verified guideline documents with a stored source file may be indexed. The
service creates citation-preserving chunks and writes them to the configured
persistent vector store. It never invents clause numbers or source text.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.config import Settings
from app.core.dependencies import (
    CurrentAuth,
    get_app_settings,
    require_capability,
)
from app.schemas.documents import GuidelineIndexResponse
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime, get_ai_runtime
from app.services.document_intelligence import DocumentIntelligenceService
from app.storage import get_storage
from app.storage.base import ObjectStorage

router = APIRouter(prefix="/guidelines", tags=["guidelines"])

CatalogueManager = Annotated[Principal, Depends(require_capability("catalogue:write"))]


@router.post(
    "/{guideline_document_id}/index",
    response_model=GuidelineIndexResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Index a verified guideline document for retrieval",
    description=(
        "Extracts the guideline source, creates citation-preserving chunks and "
        "writes them to the persistent vector store. Superseded or unverified "
        "documents are rejected. Existing chunks require replace_existing=true."
    ),
    responses={
        409: {"description": "The document is already indexed"},
        503: {"description": "Embedding or vector storage is unavailable"},
    },
)
def index_guideline(
    guideline_document_id: uuid.UUID,
    context: CurrentAuth,
    _: CatalogueManager,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    replace_existing: bool = False,
) -> GuidelineIndexResponse:
    service = DocumentIntelligenceService(
        context.session,
        runtime,
        storage,
        signed_url_ttl=settings.signed_url_ttl_seconds,
        api_prefix=settings.api_v1_prefix,
    )
    return service.index_guideline(
        context.principal,
        guideline_document_id=guideline_document_id,
        replace_existing=replace_existing,
        request_id=context.request_id,
    )
