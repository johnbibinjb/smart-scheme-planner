"""Document intelligence: DPR extraction, fact review and guideline indexing."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from ai.compliance.facts import ExtractedFactCandidate, FactExtractionResult, extract_facts
from ai.errors import AIUnavailable, DocumentExtractionError, OCRUnavailable
from ai.ingestion.chunking import (
    ClauseSpan,
    TextChunk,
    chunk_pages,
    metadata_from_values,
)
from ai.ingestion.images import extract_image_bytes
from ai.ingestion.pdf import PDFExtraction, extract_pdf_bytes
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import (
    Conflict,
    NotFound,
    PermissionDenied,
    ServiceUnavailable,
    UnprocessableEntity,
)
from app.models.catalogue import DocumentChunk, GuidelineClause
from app.models.enums import ExtractionMethod, FactStatus, ProjectStatus, UploadStatus
from app.models.projects import DocumentPage, ExtractedFact, ProjectDocument
from app.repositories.audit import AuditRepository
from app.repositories.documents import DocumentRepository
from app.repositories.engine import EngineRepository
from app.repositories.projects import ProjectRepository
from app.schemas.documents import (
    DocumentExtractionResponse,
    DocumentPageResponse,
    DocumentResponse,
    FactResponse,
    FactReviewRequest,
    FactReviewResponse,
    GuidelineIndexResponse,
)
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime
from app.storage.base import ObjectStorage, StorageError

logger = logging.getLogger("schemewise.documents.intelligence")

FACT_FIELD_KEYS: dict[str, str] = {
    "project_name": "fact.project_name",
    "project_location": "fact.project_location",
    "department": "fact.department",
    "project_category": "fact.project_category",
    "objective": "fact.objective",
    "activity": "fact.activity",
    "project_cost": "fact.cost",
    "funding_requirement": "fact.funding_requirement",
    "beneficiary": "fact.beneficiary",
    "implementation_period": "fact.implementation_period",
    "required_approval": "fact.required_approval",
    "supporting_document": "fact.supporting_document",
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"


class DocumentIntelligenceService:
    def __init__(
        self,
        session: Session,
        runtime: AIRuntime | None,
        storage: ObjectStorage,
        *,
        signed_url_ttl: int,
        api_prefix: str = "/api/v1",
    ) -> None:
        self.session = session
        self.runtime = runtime
        self.storage = storage
        self.signed_url_ttl = signed_url_ttl
        self.api_prefix = api_prefix
        self.documents = DocumentRepository(session)
        self.projects = ProjectRepository(session)
        self.engine = EngineRepository(session)
        self.audit = AuditRepository(session)

    # ------------------------------------------------------------------
    # DPR extraction
    # ------------------------------------------------------------------
    def extract(
        self,
        principal: Principal,
        *,
        document_id: uuid.UUID,
        request_id: str | None = None,
    ) -> DocumentExtractionResponse:
        if not principal.has_capability("documents:write"):
            raise PermissionDenied("Your role cannot process project documents")
        document = self._authorised_document(principal, document_id)
        if document.project.status == ProjectStatus.ARCHIVED:
            raise UnprocessableEntity(
                "Documents attached to an archived project cannot be processed"
            )
        if document.upload_status == UploadStatus.QUARANTINED:
            raise UnprocessableEntity("A quarantined document cannot be processed")
        if (
            document.upload_status == UploadStatus.EXTRACTED
            and document.page_count is not None
        ):
            raise Conflict(
                "This document has already been extracted. Upload a new version to "
                "reprocess its content."
            )
        if self.runtime is None:
            raise ServiceUnavailable(
                "Document extraction is not configured", code="ai_not_configured"
            )

        try:
            data = self.storage.read(document.storage_path)
        except StorageError as exc:
            raise ServiceUnavailable(
                "The document could not be read", code="storage_unavailable"
            ) from exc

        extraction = self._extract_bytes(data, document)

        document.upload_status = UploadStatus.EXTRACTING
        document.failure_reason = None
        self._clear_previous_attempt(document)
        self.session.flush()

        pages: list[DocumentPage] = []
        for page in extraction.pages:
            row = DocumentPage(
                project_document_id=document.id,
                page_no=page.page_no,
                text=page.text or None,
                extraction_method=ExtractionMethod(page.extraction_method),
                ocr_confidence=(
                    Decimal(str(page.ocr_confidence))
                    if page.ocr_confidence is not None
                    else None
                ),
                width_px=page.width_px,
                height_px=page.height_px,
            )
            self.session.add(row)
            pages.append(row)
        self.session.flush()

        project_payload = {
            "id": str(document.project.id),
            "code": document.project.code,
            "title": document.project.title,
            "objective_text": document.project.objective_text,
            "district": (
                document.project.district.name if document.project.district else None
            ),
            "estimated_cost": (
                str(document.project.estimated_cost)
                if document.project.estimated_cost is not None
                else None
            ),
        }
        page_payload = [
            {
                "page_no": page.page_no,
                "text": page.text,
            }
            for page in extraction.pages
            if page.text
        ]
        gemini = self.runtime.gemini
        facts_result = extract_facts(
            project=project_payload, pages=page_payload, gemini=gemini
        )
        page_by_no = {page.page_no: page for page in pages}
        facts: list[ExtractedFact] = []
        for candidate in facts_result.facts:
            fact = self._fact_row(document, candidate, page_by_no, facts_result)
            if fact is None:
                continue
            self.session.add(fact)
            facts.append(fact)

        document.page_count = extraction.page_count
        document.ocr_used = extraction.ocr_used
        document.upload_status = UploadStatus.EXTRACTED
        self.session.flush()

        self.audit.record(
            action="document.extracted",
            actor_user_id=principal.user_id,
            entity_type="project_document",
            entity_id=document.id,
            after={
                "project_id": str(document.project_id),
                "pages": len(pages),
                "candidate_facts": len(facts),
                "ocr_used": extraction.ocr_used,
                "model": facts_result.model,
            },
            request_id=request_id,
        )
        warnings = list(extraction.warnings)
        if not page_payload:
            warnings.append(
                "No text could be extracted. This document cannot currently support a "
                "compliance check; it must not be treated as an empty requirement."
            )
        return DocumentExtractionResponse(
            document=self._document_response(document),
            page_count=extraction.page_count,
            ocr_used=extraction.ocr_used,
            pages=[_page_response(page) for page in pages],
            facts=[self._fact_response(fact) for fact in facts],
            model_name=facts_result.model,
            prompt_version=facts_result.prompt_version,
            limitations=list(facts_result.limitations),
            injection_warnings=list(facts_result.injection_warnings),
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Extraction reads
    # ------------------------------------------------------------------
    def list_pages(
        self,
        principal: Principal,
        *,
        document_id: uuid.UUID,
    ) -> list[DocumentPageResponse]:
        document = self._authorised_document(principal, document_id)
        rows = self.session.scalars(
            select(DocumentPage)
            .where(DocumentPage.project_document_id == document.id)
            .order_by(DocumentPage.page_no.asc())
        ).all()
        return [_page_response(row) for row in rows]

    def list_facts(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
    ) -> list[FactResponse]:
        project = self.projects.get(project_id)
        if project is None or not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Project not found")
        rows = self.session.scalars(
            select(ExtractedFact)
            .where(ExtractedFact.project_id == project.id)
            .options(selectinload(ExtractedFact.page))
            .order_by(ExtractedFact.created_at.asc(), ExtractedFact.id.asc())
        ).all()
        return [self._fact_response(fact) for fact in rows]

    def _extract_bytes(
        self, data: bytes, document: ProjectDocument
    ) -> PDFExtraction:
        if self.runtime is None:
            raise ServiceUnavailable("Document extraction is not configured")
        try:
            if data.startswith((PNG_SIGNATURE, JPEG_SIGNATURE)):
                return extract_image_bytes(data, self.runtime.config)
            return extract_pdf_bytes(data, self.runtime.config)
        except OCRUnavailable as exc:
            raise ServiceUnavailable(
                "OCR is not available on this server; the scanned document cannot be "
                "read",
                code="ocr_unavailable",
            ) from exc
        except AIUnavailable as exc:
            raise ServiceUnavailable(
                "Document extraction is not available on this server",
                code="ai_unavailable",
            ) from exc
        except DocumentExtractionError as exc:
            raise UnprocessableEntity(str(exc)) from exc

    def _clear_previous_attempt(self, document: ProjectDocument) -> None:
        existing_facts = list(
            self.session.scalars(
                select(ExtractedFact).where(
                    ExtractedFact.project_document_id == document.id
                )
            ).all()
        )
        for fact in existing_facts:
            self.session.delete(fact)
        existing_pages = list(
            self.session.scalars(
                select(DocumentPage).where(
                    DocumentPage.project_document_id == document.id
                )
            ).all()
        )
        for page in existing_pages:
            self.session.delete(page)

    def _fact_row(
        self,
        document: ProjectDocument,
        candidate: ExtractedFactCandidate,
        page_by_no: dict[int, DocumentPage],
        result: FactExtractionResult,
    ) -> ExtractedFact | None:
        field_key = FACT_FIELD_KEYS.get(candidate.field_key)
        if field_key is None:
            return None
        page = page_by_no.get(candidate.page_no)
        value_text = candidate.value_text
        value_num = candidate.value_num
        if value_num is None and not value_text:
            return None
        confidence = min(max(candidate.confidence, Decimal(0)), Decimal(1))
        return ExtractedFact(
            project_id=document.project_id,
            project_document_id=document.id,
            document_page_id=page.id if page else None,
            field_key=field_key,
            value_text=value_text if value_num is None else None,
            value_num=value_num,
            confidence=confidence,
            extraction_model=result.model,
            prompt_version=result.prompt_version,
            status=FactStatus.EXTRACTED,
        )

    # ------------------------------------------------------------------
    # Fact review
    # ------------------------------------------------------------------
    def review_fact(
        self,
        principal: Principal,
        *,
        fact_id: uuid.UUID,
        payload: FactReviewRequest,
        request_id: str | None = None,
    ) -> FactReviewResponse:
        if not principal.has_capability("compliance:run"):
            raise PermissionDenied("Your role cannot review extracted facts")
        fact = self.session.get(ExtractedFact, fact_id)
        if fact is None:
            raise NotFound("Extracted fact not found")
        project = fact.project
        if not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Extracted fact not found")
        if fact.status in {FactStatus.CORRECTED, FactStatus.REJECTED}:
            raise Conflict("This fact has already been superseded or rejected")
        if fact.status == FactStatus.CONFIRMED and payload.status != "corrected":
            raise Conflict("This fact has already been confirmed")

        now = datetime.now(UTC)
        before = fact.status.value
        replaced_id: uuid.UUID | None = None

        if payload.status == "confirmed":
            if _any_value(payload):
                raise UnprocessableEntity(
                    "A confirmation cannot change the extracted value; use a correction"
                )
            fact.status = FactStatus.CONFIRMED
            fact.reviewed_by = principal.user_id
            fact.reviewed_at = now
            fact.reviewer_note = payload.reviewer_note
            result = fact
        elif payload.status == "rejected":
            if _any_value(payload):
                raise UnprocessableEntity(
                    "A rejection cannot change the extracted value"
                )
            fact.status = FactStatus.REJECTED
            fact.reviewed_by = principal.user_id
            fact.reviewed_at = now
            fact.reviewer_note = payload.reviewer_note or "Rejected by officer"
            result = fact
        else:
            if not payload.reviewer_note or not payload.reviewer_note.strip():
                raise UnprocessableEntity(
                    "A correction requires a reviewer note explaining the change"
                )
            if not _exactly_one_value(payload):
                raise UnprocessableEntity(
                    "A correction must supply exactly one typed value"
                )
            replaced_id = fact.id
            corrected = ExtractedFact(
                project_id=fact.project_id,
                project_document_id=fact.project_document_id,
                document_page_id=fact.document_page_id,
                field_key=fact.field_key,
                value_text=payload.value_text,
                value_num=payload.value_num,
                value_bool=payload.value_bool,
                value_date=payload.value_date,
                value_json=payload.value_json,
                confidence=Decimal("1.0000"),
                extraction_model="officer_correction",
                prompt_version=None,
                status=FactStatus.CORRECTED,
                reviewed_by=principal.user_id,
                reviewed_at=now,
                reviewer_note=payload.reviewer_note,
            )
            self.session.add(corrected)
            fact.status = FactStatus.REJECTED
            fact.reviewed_by = principal.user_id
            fact.reviewed_at = now
            fact.reviewer_note = payload.reviewer_note
            result = corrected

        try:
            self.session.flush()
        except IntegrityError as exc:
            self.session.rollback()
            raise Conflict("The fact could not be updated") from exc

        self.audit.record(
            action="fact.reviewed",
            actor_user_id=principal.user_id,
            entity_type="extracted_fact",
            entity_id=result.id,
            before={"status": before},
            after={
                "status": result.status.value,
                "field_key": result.field_key,
                "replaced_fact_id": str(replaced_id) if replaced_id else None,
            },
            request_id=request_id,
        )
        return FactReviewResponse(
            fact=self._fact_response(result), replaced_fact_id=replaced_id
        )

    # ------------------------------------------------------------------
    # Guideline indexing
    # ------------------------------------------------------------------
    def index_guideline(
        self,
        principal: Principal,
        *,
        guideline_document_id: uuid.UUID,
        replace_existing: bool,
        request_id: str | None = None,
    ) -> GuidelineIndexResponse:
        if not principal.has_capability("catalogue:write"):
            raise PermissionDenied("Your role cannot index guideline documents")
        document = self.engine.get_guideline_document(guideline_document_id)
        if document is None:
            raise NotFound("Guideline document not found")
        if document.verification_status.value != "verified":
            raise UnprocessableEntity(
                "Only a verified guideline document may be indexed for retrieval"
            )
        if not document.storage_path:
            raise UnprocessableEntity(
                "The guideline document has no stored source file to index"
            )
        if self.runtime is None:
            raise ServiceUnavailable(
                "Guideline indexing is not configured", code="ai_not_configured"
            )
        retrieval = self.runtime.require_indexing()

        existing_chunks = self.session.scalar(
            select(DocumentChunk.id)
            .join(GuidelineClause, GuidelineClause.id == DocumentChunk.guideline_clause_id)
            .where(GuidelineClause.guideline_document_id == document.id)
            .limit(1)
        )
        if existing_chunks is not None and not replace_existing:
            raise Conflict(
                "This guideline document is already indexed. Use replace_existing=true "
                "to rebuild its chunks."
            )

        try:
            data = self.storage.read(document.storage_path)
        except StorageError as exc:
            raise ServiceUnavailable(
                "The guideline source file could not be read",
                code="storage_unavailable",
            ) from exc
        extraction = self._extract_bytes(data, document)  # type: ignore[arg-type]
        if not any(page.text.strip() for page in extraction.pages):
            raise UnprocessableEntity(
                "No text could be extracted from the guideline source file"
            )

        if existing_chunks is not None:
            clause_ids = select(GuidelineClause.id).where(
                GuidelineClause.guideline_document_id == document.id
            )
            self.session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.guideline_clause_id.in_(clause_ids)
                )
            )
            self.session.flush()

        scheme_version = document.scheme_version
        scheme = scheme_version.scheme if scheme_version else None
        source = document.source_record
        metadata = metadata_from_values(
            guideline_document_id=str(document.id),
            title=document.title,
            scheme_id=str(scheme.id) if scheme else None,
            scheme_code=scheme.code if scheme else None,
            scheme_name=scheme.name if scheme else None,
            scheme_version_id=str(scheme_version.id) if scheme_version else None,
            version_label=document.version_label,
            department=(
                scheme.sponsoring_department.name
                if scheme and scheme.sponsoring_department
                else None
            ),
            source_url=source.url if source else None,
            publication_date=source.retrieved_at.date() if source else None,
            effective_from=document.effective_from,
            effective_to=document.effective_to,
            verification_status=document.verification_status.value,
            is_synthetic=document.is_synthetic,
            language=document.language,
        )

        clauses_created = 0
        clause_spans = [
            ClauseSpan(
                clause_id=str(clause.id),
                clause_no=clause.clause_no,
                heading=clause.heading,
                page_from=clause.page_from,
                page_to=clause.page_to,
            )
            for clause in sorted(document.clauses, key=lambda row: (row.page_from, row.id))
        ]
        chunks: list[TextChunk] = []
        if clause_spans:
            chunks = chunk_pages(
                extraction.pages, metadata, self.runtime.config, clauses=clause_spans
            )
        if not chunks:
            # No reviewed clause span overlaps the extracted pages, so fall back
            # to page chunks. A structural clause is created for every page that
            # carries source text; no clause number is invented.
            chunks = chunk_pages(extraction.pages, metadata, self.runtime.config)
            chunks, clauses_created = self._create_structural_clauses(
                document, extraction, chunks
            )

        if not chunks:
            raise UnprocessableEntity(
                "The guideline source produced no indexable text chunks"
            )

        vector_ids = retrieval.index_chunks(chunks)
        now = datetime.now(UTC)
        for chunk, vector_id in zip(chunks, vector_ids, strict=True):
            if not chunk.clause_id:
                raise UnprocessableEntity(
                    "A guideline chunk could not be linked to a clause"
                )
            self.session.add(
                DocumentChunk(
                    guideline_clause_id=uuid.UUID(chunk.clause_id),
                    chunk_index=chunk.index,
                    text=chunk.text,
                    token_count=len(chunk.text.split()),
                    embedding_model=retrieval.embedder.name,
                    embedding_dim=retrieval.embedder.dimension,
                    vector_id=vector_id,
                    indexed_at=now,
                )
            )
        document.page_count = extraction.page_count
        self.session.flush()

        self.audit.record(
            action="guideline.indexed",
            actor_user_id=principal.user_id,
            entity_type="guideline_document",
            entity_id=document.id,
            after={
                "chunks": len(chunks),
                "clauses_created": clauses_created,
                "embedding_model": retrieval.embedder.name,
                "vector_store": self.runtime.config.vector_store_backend,
            },
            request_id=request_id,
        )
        warnings = list(extraction.warnings)
        empty_pages = [
            page.page_no for page in extraction.pages if not page.text.strip()
        ]
        if empty_pages:
            warnings.append(
                "Pages without extractable text were not indexed: "
                + ", ".join(str(number) for number in empty_pages)
            )
        return GuidelineIndexResponse(
            guideline_document_id=document.id,
            page_count=extraction.page_count,
            clauses_created=clauses_created,
            chunks_indexed=len(chunks),
            embedding_model=retrieval.embedder.name,
            vector_store=self.runtime.config.vector_store_backend,
            warnings=warnings,
        )

    def _create_structural_clauses(
        self,
        document,
        extraction: PDFExtraction,
        chunks: list[TextChunk],
    ) -> tuple[list[TextChunk], int]:
        page_text = {page.page_no: page.text for page in extraction.pages}
        groups: dict[int, list[TextChunk]] = {}
        for chunk in chunks:
            groups.setdefault(chunk.page_from, []).append(chunk)

        updated: list[TextChunk] = []
        created = 0
        for page_no in sorted(groups):
            body = page_text.get(page_no, "").strip()
            if not body:
                continue
            heading = groups[page_no][0].section_title
            clause = GuidelineClause(
                guideline_document_id=document.id,
                clause_no=None,
                parent_clause_id=None,
                heading=heading,
                text=body,
                page_from=page_no,
                page_to=page_no,
            )
            self.session.add(clause)
            self.session.flush()
            created += 1
            for chunk in groups[page_no]:
                updated.append(
                    replace(
                        chunk,
                        clause_id=str(clause.id),
                        clause_no=None,
                    )
                )
        return updated, created

    # ------------------------------------------------------------------
    def _authorised_document(
        self, principal: Principal, document_id: uuid.UUID
    ) -> ProjectDocument:
        document = self.documents.get(document_id)
        if document is None:
            raise NotFound("Document not found")
        project = document.project
        if not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Document not found")
        return document

    def _document_response(self, document: ProjectDocument) -> DocumentResponse:
        signed = self.storage.signed_url(document.storage_path, self.signed_url_ttl)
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
            download_url=signed or f"{self.api_prefix}/documents/{document.id}/content",
            download_expires_in=self.signed_url_ttl if signed else None,
        )

    def _fact_response(self, fact: ExtractedFact) -> FactResponse:
        return FactResponse(
            id=fact.id,
            project_id=fact.project_id,
            project_document_id=fact.project_document_id,
            document_page_id=fact.document_page_id,
            page_no=fact.page.page_no if fact.page else None,
            field_key=fact.field_key,
            value_text=fact.value_text,
            value_num=fact.value_num,
            value_bool=fact.value_bool,
            value_date=fact.value_date,
            value_json=fact.value_json,
            confidence=fact.confidence,
            extraction_model=fact.extraction_model,
            prompt_version=fact.prompt_version,
            status=fact.status,
            reviewed_by=fact.reviewed_by,
            reviewed_at=fact.reviewed_at,
            reviewer_note=fact.reviewer_note,
            created_at=fact.created_at,
        )


def _page_response(page: DocumentPage) -> DocumentPageResponse:
    return DocumentPageResponse(
        id=page.id,
        page_no=page.page_no,
        extraction_method=page.extraction_method,
        ocr_confidence=page.ocr_confidence,
        width_px=page.width_px,
        height_px=page.height_px,
        character_count=len(page.text or ""),
    )


def _any_value(payload: FactReviewRequest) -> bool:
    return any(
        value is not None
        for value in (
            payload.value_text,
            payload.value_num,
            payload.value_bool,
            payload.value_date,
            payload.value_json,
        )
    )


def _exactly_one_value(payload: FactReviewRequest) -> bool:
    return (
        sum(
            1
            for value in (
                payload.value_text,
                payload.value_num,
                payload.value_bool,
                payload.value_date,
                payload.value_json,
            )
            if value is not None
        )
        == 1
    )


__all__ = ["FACT_FIELD_KEYS", "DocumentIntelligenceService"]
