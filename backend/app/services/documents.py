"""Secure project document upload, retrieval and deletion."""

from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    Conflict,
    NotFound,
    PayloadTooLarge,
    PermissionDenied,
    ServiceUnavailable,
    UnprocessableEntity,
    UnsupportedMediaType,
)
from app.models.enums import ProjectStatus, UploadStatus
from app.models.projects import ProjectDocument
from app.repositories.audit import AuditRepository
from app.repositories.documents import DocumentRepository
from app.repositories.projects import ProjectRepository
from app.schemas.documents import DocumentResponse
from app.security.principal import Principal
from app.storage.base import DocumentContent, ObjectStorage, StorageError

logger = logging.getLogger("schemewise.documents")

MAX_DB_BYTES = 26_214_400
SIGNATURES: tuple[tuple[bytes, str, str], ...] = (
    (b"%PDF-", "application/pdf", ".pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
)
DECLARED_MIME_ALIASES = {"image/jpg": "image/jpeg"}
ALLOWED_DOCUMENT_TYPES = {
    "dpr",
    "estimate",
    "administrative_approval",
    "land_record",
    "beneficiary_list",
    "other",
}


@dataclass(frozen=True)
class UploadPayload:
    filename: str
    content_type: str | None
    data: bytes


def sanitise_filename(filename: str) -> str:
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(char for char in name if ord(char) >= 32).strip()
    if not name:
        raise UnprocessableEntity("A filename is required", details={"field": "file"})
    if len(name) > 255:
        raise UnprocessableEntity("The filename is too long", details={"field": "file"})
    return name


def sniff_mime(data: bytes) -> tuple[str, str]:
    for signature, mime_type, extension in SIGNATURES:
        if data.startswith(signature):
            return mime_type, extension
    raise UnsupportedMediaType(
        "Only PDF, PNG and JPEG documents are accepted",
        details={"allowed": ["application/pdf", "image/png", "image/jpeg"]},
    )


def validate_upload(
    payload: UploadPayload,
    *,
    document_type: str,
    max_bytes: int,
) -> tuple[str, str, str]:
    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise UnprocessableEntity(
            "Unknown document type", details={"allowed": sorted(ALLOWED_DOCUMENT_TYPES)}
        )
    size = len(payload.data)
    if size <= 0:
        raise UnprocessableEntity("The uploaded file is empty")
    if size > min(max_bytes, MAX_DB_BYTES):
        raise PayloadTooLarge(
            "The uploaded file exceeds the maximum permitted size",
            details={"max_bytes": min(max_bytes, MAX_DB_BYTES)},
        )

    filename = sanitise_filename(payload.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise UnsupportedMediaType("The file extension is not permitted")

    detected, extension = sniff_mime(payload.data)
    declared = (payload.content_type or "").split(";")[0].strip().lower()
    declared = DECLARED_MIME_ALIASES.get(declared, declared)
    if declared not in {detected, "application/octet-stream"}:
        raise UnsupportedMediaType(
            "The declared file type does not match the file content",
            details={"declared": declared or None, "detected": detected},
        )
    if document_type == "dpr" and detected != "application/pdf":
        raise UnsupportedMediaType("A DPR must be a PDF document")

    normalised_suffix = ".jpg" if detected == "image/jpeg" else extension
    return detected, normalised_suffix, filename


class DocumentService:
    def __init__(
        self,
        session: Session,
        storage: ObjectStorage,
        *,
        max_upload_bytes: int,
        signed_url_ttl: int,
        api_prefix: str = "/api/v1",
    ) -> None:
        self.session = session
        self.storage = storage
        self.max_upload_bytes = max_upload_bytes
        self.signed_url_ttl = signed_url_ttl
        self.api_prefix = api_prefix
        self.documents = DocumentRepository(session)
        self.projects = ProjectRepository(session)
        self.audit = AuditRepository(session)

    def upload(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        document_type: str,
        payload: UploadPayload,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> DocumentResponse:
        if not principal.has_capability("documents:write"):
            raise PermissionDenied("Your role cannot upload project documents")
        project = self.projects.get(project_id)
        if project is None or not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Project not found")
        if project.status == ProjectStatus.ARCHIVED:
            raise UnprocessableEntity("Documents cannot be added to an archived project")

        mime_type, suffix, filename = validate_upload(
            payload, document_type=document_type, max_bytes=self.max_upload_bytes
        )
        checksum = hashlib.sha256(payload.data).hexdigest()
        if self.documents.checksum_exists(project_id, checksum):
            raise Conflict("This document has already been uploaded to the project")

        key = f"projects/{project_id}/{uuid.uuid4().hex}{suffix}"
        try:
            self.storage.put(key, payload.data, mime_type)
        except StorageError as exc:
            logger.warning("document storage upload failed for project %s", project_id)
            raise ServiceUnavailable(
                "The document could not be stored", code="storage_unavailable"
            ) from exc

        document = ProjectDocument(
            project_id=project_id,
            document_type=document_type,
            original_filename=filename,
            mime_type=mime_type,
            detected_mime_type=mime_type,
            size_bytes=len(payload.data),
            checksum_sha256=checksum,
            storage_path=key,
            upload_status=UploadStatus.UPLOADED,
            uploaded_by=principal.user_id,
        )
        try:
            self.documents.add(document)
        except IntegrityError as exc:
            self.session.rollback()
            self._delete_quietly(key)
            raise Conflict("This document has already been uploaded to the project") from exc
        except Exception:
            self._delete_quietly(key)
            raise

        self.audit.record(
            action="document.uploaded",
            actor_user_id=principal.user_id,
            entity_type="project_document",
            entity_id=document.id,
            after={
                "project_id": str(project_id),
                "document_type": document_type,
                "size_bytes": len(payload.data),
                "checksum_sha256": checksum,
            },
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        return self._response(document)

    def get(self, principal: Principal, document_id: uuid.UUID) -> DocumentResponse:
        if not principal.has_capability("documents:read"):
            raise PermissionDenied("Your role cannot read project documents")
        document = self._authorised_document(principal, document_id)
        return self._response(document)

    def list_for_project(
        self, principal: Principal, project_id: uuid.UUID
    ) -> list[DocumentResponse]:
        if not principal.has_capability("documents:read"):
            raise PermissionDenied("Your role cannot read project documents")
        project = self.projects.get(project_id)
        if project is None or not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Project not found")
        return [
            self._response(document)
            for document in self.documents.list_for_project(project_id)
        ]

    def content(self, principal: Principal, document_id: uuid.UUID) -> DocumentContent:
        if not principal.has_capability("documents:read"):
            raise PermissionDenied("Your role cannot read project documents")
        document = self._authorised_document(principal, document_id)
        try:
            url = self.storage.signed_url(document.storage_path, self.signed_url_ttl)
        except StorageError as exc:
            raise ServiceUnavailable(
                "The document could not be accessed", code="storage_unavailable"
            ) from exc
        if url:
            return DocumentContent(
                kind="redirect",
                media_type=document.mime_type,
                filename=document.original_filename,
                url=url,
            )
        try:
            data = self.storage.read(document.storage_path)
        except StorageError as exc:
            raise ServiceUnavailable(
                "The document could not be read", code="storage_unavailable"
            ) from exc
        return DocumentContent(
            kind="file",
            media_type=document.mime_type,
            filename=document.original_filename,
            data=data,
        )

    def delete(
        self,
        principal: Principal,
        document_id: uuid.UUID,
        *,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> None:
        if not principal.has_capability("documents:write"):
            raise PermissionDenied("Your role cannot delete project documents")
        document = self._authorised_document(principal, document_id, lock=True)
        if document.project.status != ProjectStatus.DRAFT:
            raise UnprocessableEntity(
                "Documents can only be deleted while the project is a draft"
            )
        key = document.storage_path
        self.audit.record(
            action="document.deleted",
            actor_user_id=principal.user_id,
            entity_type="project_document",
            entity_id=document.id,
            before={
                "project_id": str(document.project_id),
                "document_type": document.document_type,
                "checksum_sha256": document.checksum_sha256,
            },
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        self.documents.delete(document)
        self._delete_quietly(key)

    def _authorised_document(
        self, principal: Principal, document_id: uuid.UUID, *, lock: bool = False
    ) -> ProjectDocument:
        document = self.documents.get(document_id, lock=lock)
        if document is None:
            raise NotFound("Document not found")
        project = document.project
        if not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Document not found")
        return document

    def _response(self, document: ProjectDocument) -> DocumentResponse:
        signed = self.storage.signed_url(document.storage_path, self.signed_url_ttl)
        download_url = signed or f"{self.api_prefix}/documents/{document.id}/content"
        return DocumentResponse(
            id=document.id,
            project_id=document.project_id,
            document_type=document.document_type,
            original_filename=document.original_filename,
            mime_type=document.mime_type,
            detected_mime_type=document.detected_mime_type,
            size_bytes=document.size_bytes,
            checksum_sha256=document.checksum_sha256,
            upload_status=document.upload_status,
            ocr_used=document.ocr_used,
            page_count=document.page_count,
            uploaded_by=document.uploaded_by,
            created_at=document.created_at,
            download_url=download_url,
            download_expires_in=self.signed_url_ttl if signed else None,
        )

    def _delete_quietly(self, key: str) -> None:
        try:
            self.storage.delete(key)
        except StorageError:
            logger.warning("stored document object could not be removed")
