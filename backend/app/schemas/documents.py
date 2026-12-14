"""Project document upload and metadata contracts."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.enums import ExtractionMethod, FactStatus, UploadStatus

DOCUMENT_TYPES = (
    "dpr",
    "estimate",
    "administrative_approval",
    "land_record",
    "beneficiary_list",
    "other",
)


class DocumentResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    document_type: str
    original_filename: str
    mime_type: str
    detected_mime_type: str | None
    size_bytes: int
    checksum_sha256: str
    upload_status: UploadStatus
    ocr_used: bool
    page_count: int | None
    uploaded_by: uuid.UUID
    created_at: datetime
    # A short-lived, private access URL. It is never a public bucket URL.
    download_url: str | None = None
    download_expires_in: int | None = None


class DocumentPageResponse(BaseModel):
    id: uuid.UUID
    page_no: int
    extraction_method: ExtractionMethod
    ocr_confidence: Decimal | None
    width_px: int | None
    height_px: int | None
    character_count: int


class FactResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_document_id: uuid.UUID | None
    document_page_id: uuid.UUID | None
    page_no: int | None
    field_key: str
    value_text: str | None
    value_num: Decimal | None
    value_bool: bool | None
    value_date: date | None
    value_json: dict[str, Any] | None
    confidence: Decimal
    extraction_model: str | None
    prompt_version: str | None
    status: FactStatus
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    reviewer_note: str | None
    created_at: datetime


class DocumentExtractionResponse(BaseModel):
    document: DocumentResponse
    page_count: int
    ocr_used: bool
    pages: list[DocumentPageResponse]
    facts: list[FactResponse]
    model_name: str
    prompt_version: str
    limitations: list[str]
    injection_warnings: list[str]
    warnings: list[str]


class FactReviewRequest(BaseModel):
    status: Literal["confirmed", "corrected", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=2000)
    value_text: str | None = Field(default=None, max_length=10_000)
    value_num: Decimal | None = None
    value_bool: bool | None = None
    value_date: date | None = None
    value_json: dict[str, Any] | None = None


class FactReviewResponse(BaseModel):
    fact: FactResponse
    replaced_fact_id: uuid.UUID | None = None


class GuidelineIndexResponse(BaseModel):
    guideline_document_id: uuid.UUID
    page_count: int
    clauses_created: int
    chunks_indexed: int
    embedding_model: str
    vector_store: str
    warnings: list[str]
