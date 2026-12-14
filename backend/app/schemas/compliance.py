"""Compliance assessment response contracts (reads only in Phase 2)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import (
    CheckStatus,
    EvidenceSufficiency,
    MissingItemType,
    RuleCategory,
    RunStatus,
)


class AssessRequest(BaseModel):
    project_id: uuid.UUID
    scheme_version_id: uuid.UUID
    guideline_document_id: uuid.UUID | None = None
    rule_set_id: uuid.UUID | None = None
    assessment_date: date | None = None


class AssessmentSummaryResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    scheme_version_id: uuid.UUID
    scheme_code: str
    scheme_name: str
    scheme_version_no: int
    status: RunStatus
    evidence_sufficiency: EvidenceSufficiency | None
    created_at: datetime
    completed_at: datetime | None


class CheckResultResponse(BaseModel):
    id: uuid.UUID
    rule_id: uuid.UUID
    rule_code: str
    category: RuleCategory
    severity: str
    title: str
    status: CheckStatus
    reason: str
    inputs_used: dict[str, Any]
    clause_id: uuid.UUID | None
    clause_no: str | None
    evidence_document_id: uuid.UUID | None
    evidence_page_no: int | None
    explanation: str | None


class MissingItemResponse(BaseModel):
    id: uuid.UUID
    item_type: MissingItemType
    description: str
    rule_id: uuid.UUID | None
    required_document_code: str | None
    corrective_action: str | None
    priority: int = Field(ge=1, le=5)


class OfficerReviewResponse(BaseModel):
    id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewer_name: str | None
    note: str
    disagrees_with_result: bool
    created_at: datetime


class AssessmentResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    scheme_version_id: uuid.UUID
    scheme_code: str
    scheme_name: str
    scheme_version_no: int
    rule_set_id: uuid.UUID
    guideline_document_id: uuid.UUID
    status: RunStatus
    evidence_sufficiency: EvidenceSufficiency | None
    model_provider: str | None
    model_name: str | None
    prompt_version: str | None
    initiated_by: uuid.UUID
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    results: list[CheckResultResponse]
    missing_items: list[MissingItemResponse]
    reviews: list[OfficerReviewResponse]


class OfficerReviewRequest(BaseModel):
    note: str = Field(min_length=3, max_length=4000)
    disagrees_with_result: bool = False


class ReportResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    assessment_run_id: uuid.UUID | None
    report_type: str
    status: str
    generated_by: uuid.UUID
    generated_at: datetime
    checksum_sha256: str | None
    content_snapshot: dict[str, Any]
