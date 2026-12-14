"""Private project-document upload and retrieval."""

from __future__ import annotations

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.dependencies import CurrentAuth, get_app_settings
from app.core.errors import PayloadTooLarge
from app.schemas.documents import (
    DOCUMENT_TYPES,
    DocumentExtractionResponse,
    DocumentPageResponse,
    DocumentResponse,
    FactResponse,
    FactReviewRequest,
    FactReviewResponse,
)
from app.services.ai_runtime import AIRuntime, get_ai_runtime
from app.services.document_intelligence import DocumentIntelligenceService
from app.services.documents import DocumentService, UploadPayload
from app.storage import get_storage
from app.storage.base import ObjectStorage

router = APIRouter(tags=["documents"])

NO_SNIFF_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store",
}


def _document_service(
    session: Session,
    storage: ObjectStorage,
    settings: Settings,
) -> DocumentService:
    return DocumentService(
        session,
        storage,
        max_upload_bytes=settings.max_upload_bytes,
        signed_url_ttl=settings.signed_url_ttl_seconds,
        api_prefix=settings.api_v1_prefix,
    )


def _intelligence_service(
    session: Session,
    storage: ObjectStorage,
    settings: Settings,
    runtime: AIRuntime,
) -> DocumentIntelligenceService:
    return DocumentIntelligenceService(
        session,
        runtime,
        storage,
        signed_url_ttl=settings.signed_url_ttl_seconds,
        api_prefix=settings.api_v1_prefix,
    )


@router.post(
    "/projects/{project_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a DPR or supporting document",
    description=(
        "Validates the extension, declared MIME type, signature and size before "
        "writing to private storage under a generated key. Duplicate content in the "
        "same project is rejected. The response never exposes the storage path."
    ),
    responses={
        413: {"description": "File exceeds the configured upload limit"},
        415: {"description": "File type is not permitted or does not match its content"},
        409: {"description": "The same document was already uploaded"},
    },
)
async def upload_document(
    project_id: uuid.UUID,
    request: Request,
    context: CurrentAuth,
    document_type: Annotated[str, Form(description="One of: " + ", ".join(DOCUMENT_TYPES))],
    file: Annotated[UploadFile, File()],
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> DocumentResponse:
    limit = settings.max_upload_bytes

    declared_length = request.headers.get("content-length")
    if declared_length and declared_length.isdigit() and int(declared_length) > limit + 65_536:
        raise PayloadTooLarge(
            "The uploaded file exceeds the maximum permitted size",
            details={"max_bytes": limit},
        )

    data = await file.read(limit + 1)
    await file.close()
    if len(data) > limit:
        raise PayloadTooLarge(
            "The uploaded file exceeds the maximum permitted size",
            details={"max_bytes": limit},
        )

    service = _document_service(context.session, storage, settings)
    filename = file.filename or ""
    content_type = file.content_type
    # The route is async only to await the upload. Database and storage work is
    # synchronous, so run it in the threadpool instead of blocking the event loop.
    return await run_in_threadpool(
        service.upload,
        context.principal,
        project_id=project_id,
        document_type=document_type,
        payload=UploadPayload(
            filename=filename,
            content_type=content_type,
            data=data,
        ),
        request_id=context.request_id,
        client_ip=context.client_ip,
        user_agent=context.user_agent,
    )


@router.get(
    "/projects/{project_id}/documents",
    response_model=list[DocumentResponse],
    summary="List documents attached to a project",
    description=(
        "Returns metadata for documents the caller may access. Bytes remain behind "
        "the authenticated content endpoint or a short-lived signed URL."
    ),
)
def list_documents(
    project_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> list[DocumentResponse]:
    return _document_service(context.session, storage, settings).list_for_project(
        context.principal, project_id
    )


@router.get(
    "/documents/{document_id}",
    response_model=DocumentResponse,
    summary="Get document metadata",
    description=(
        "Metadata is scoped to projects the caller may access. When Supabase Storage "
        "is active, the response includes a short-lived signed URL; otherwise the "
        "authenticated content endpoint is returned."
    ),
)
def get_document(
    document_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> DocumentResponse:
    return _document_service(context.session, storage, settings).get(
        context.principal, document_id
    )


@router.get(
    "/documents/{document_id}/content",
    summary="Download a private document",
    description=(
        "Re-checks authorization before returning bytes or redirecting to a signed "
        "URL. Responses are marked no-store and nosniff."
    ),
    response_class=Response,
)
def download_document(
    document_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> Response:
    content = _document_service(context.session, storage, settings).content(
        context.principal, document_id
    )
    if content.kind == "redirect" and content.url:
        return RedirectResponse(content.url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    filename = content.filename.replace('"', "_").replace("\\", "_")
    ascii_name = filename.encode("ascii", "ignore").decode().strip() or "document"
    headers = dict(NO_SNIFF_HEADERS)
    headers["Content-Disposition"] = (
        f"attachment; filename=\"{ascii_name}\"; "
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
    return Response(content=content.data or b"", media_type=content.media_type, headers=headers)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
    description=(
        "Only permitted while the owning project is a draft. The stored object is "
        "removed after the database row is deleted."
    ),
)
def delete_document(
    document_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> Response:
    _document_service(context.session, storage, settings).delete(
        context.principal,
        document_id,
        request_id=context.request_id,
        client_ip=context.client_ip,
        user_agent=context.user_agent,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/documents/{document_id}/extract",
    response_model=DocumentExtractionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Extract page text and candidate facts from a DPR",
    description=(
        "Runs PyMuPDF text extraction, page-level OCR when enabled and configured, "
        "and conservative fact extraction. Facts are stored as candidates with a "
        "page reference and confidence; they do not affect rules until reviewed."
    ),
    responses={
        409: {"description": "This document has already been extracted"},
        503: {"description": "Extraction, OCR or storage is unavailable"},
    },
)
def extract_document(
    document_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> DocumentExtractionResponse:
    return _intelligence_service(context.session, storage, settings, runtime).extract(
        context.principal,
        document_id=document_id,
        request_id=context.request_id,
    )


@router.get(
    "/documents/{document_id}/pages",
    response_model=list[DocumentPageResponse],
    summary="List extracted pages of a document",
    description=(
        "Returns page-level extraction metadata without the page text. Page text is "
        "returned in the extraction response and remains behind project scope."
    ),
)
def list_document_pages(
    document_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> list[DocumentPageResponse]:
    return _intelligence_service(
        context.session, storage, settings, runtime
    ).list_pages(context.principal, document_id=document_id)


@router.get(
    "/projects/{project_id}/facts",
    response_model=list[FactResponse],
    summary="List extracted and reviewed project facts",
    description=(
        "Facts carry their page reference, confidence and review state. A fact that "
        "has not been confirmed is not silently used by a compliance rule."
    ),
)
def list_project_facts(
    project_id: uuid.UUID,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> list[FactResponse]:
    return _intelligence_service(
        context.session, storage, settings, runtime
    ).list_facts(context.principal, project_id=project_id)


@router.post(
    "/facts/{fact_id}/review",
    response_model=FactReviewResponse,
    summary="Confirm, correct or reject an extracted fact",
    description=(
        "A correction requires a reviewer note and exactly one typed value. The "
        "original extracted fact is rejected and a corrected fact is inserted, so "
        "the audit trail never loses the machine-extracted value."
    ),
    responses={
        409: {"description": "The fact was already reviewed"},
        422: {"description": "The correction payload is ambiguous"},
    },
)
def review_fact(
    fact_id: uuid.UUID,
    payload: FactReviewRequest,
    context: CurrentAuth,
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[ObjectStorage, Depends(get_storage)],
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> FactReviewResponse:
    return _intelligence_service(
        context.session, storage, settings, runtime
    ).review_fact(
        context.principal,
        fact_id=fact_id,
        payload=payload,
        request_id=context.request_id,
    )
