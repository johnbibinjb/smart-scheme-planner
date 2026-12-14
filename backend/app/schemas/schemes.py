"""Scheme catalogue response contracts."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.enums import SchemeLevel, VerificationStatus


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str


class SourceSummary(BaseModel):
    id: uuid.UUID
    title: str
    publisher: str
    source_type: str
    official_reference_no: str | None
    url: str | None
    retrieved_at: datetime
    checksum_sha256: str | None
    is_synthetic: bool


class VersionSummary(BaseModel):
    id: uuid.UUID
    version_no: int
    effective_from: date
    effective_to: date | None
    verification_status: VerificationStatus
    is_synthetic: bool
    source: SourceSummary | None


class SchemeListItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    scheme_level: SchemeLevel
    theme: str | None
    is_active: bool
    version: VersionSummary
    categories: list[CategoryResponse] = []


class GuidelineDocumentResponse(BaseModel):
    id: uuid.UUID
    title: str
    doc_type: str
    version_label: str | None
    effective_from: date | None
    effective_to: date | None
    verification_status: VerificationStatus
    language: str
    page_count: int | None
    source_record_id: uuid.UUID


class CriterionResponse(BaseModel):
    id: uuid.UUID
    criterion_code: str
    title: str
    description: str
    applies_to: str
    is_mandatory: bool
    rule_id: uuid.UUID | None
    clause_id: uuid.UUID | None


class PermittedActivityResponse(BaseModel):
    id: uuid.UUID
    activity_code: str
    description: str
    max_funding_share_pct: Decimal | None
    clause_id: uuid.UUID | None


class RestrictionResponse(BaseModel):
    id: uuid.UUID
    restriction_code: str
    description: str
    severity: str
    clause_id: uuid.UUID | None


class FundingConditionResponse(BaseModel):
    id: uuid.UUID
    component: str
    funding_pattern: str
    central_share_pct: Decimal | None
    state_share_pct: Decimal | None
    beneficiary_share_pct: Decimal | None
    max_amount: Decimal | None
    unit_basis: str | None
    clause_id: uuid.UUID | None


class RequiredDocumentResponse(BaseModel):
    id: uuid.UUID
    document_code: str
    name: str
    accepted_formats: list[str]
    is_mandatory: bool
    stage: str
    clause_id: uuid.UUID | None


class AuthorityResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    govt_level: str
    authority_role: str


class TimelineStageResponse(BaseModel):
    id: uuid.UUID
    stage: str
    sequence: int
    title: str
    typical_days: int | None
    authority: AuthorityResponse | None
    clause_id: uuid.UUID | None


class SchemeDetail(SchemeListItem):
    sponsoring_department_id: uuid.UUID | None
    guideline_documents: list[GuidelineDocumentResponse]
    eligibility_criteria: list[CriterionResponse]
    permitted_activities: list[PermittedActivityResponse]
    restrictions: list[RestrictionResponse]
    funding_conditions: list[FundingConditionResponse]
    required_documents: list[RequiredDocumentResponse]
    authorities: list[AuthorityResponse]
    timeline_stages: list[TimelineStageResponse]
