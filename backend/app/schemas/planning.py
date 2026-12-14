"""Planning Engine requests and traceable response contracts."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ConvergenceOutcome, RunStatus, VerificationStatus


class AnalyzeRequest(BaseModel):
    project_id: uuid.UUID
    description: str | None = Field(default=None, max_length=5000)
    assessment_date: date | None = None


class RecommendRequest(BaseModel):
    project_id: uuid.UUID
    limit: int = Field(default=10, ge=1, le=50)
    assessment_date: date | None = None


class CompareRequest(BaseModel):
    project_id: uuid.UUID
    scheme_version_ids: list[uuid.UUID] = Field(min_length=2, max_length=10)


class ConvergenceRequest(BaseModel):
    project_id: uuid.UUID
    scheme_version_ids: list[uuid.UUID] = Field(min_length=2, max_length=2)
    combined_funding_pct: float | None = Field(default=None, ge=0, le=100)
    conditions_confirmed: bool | None = None


class RoadmapRequest(BaseModel):
    project_id: uuid.UUID
    scheme_version_ids: list[uuid.UUID] = Field(min_length=1, max_length=5)


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------
class CitationResponse(BaseModel):
    guideline_document_id: str
    document_title: str
    scheme_id: str | None = None
    scheme_name: str | None = None
    scheme_version_id: str | None = None
    guideline_version: str | None = None
    source_url: str | None = None
    clause_id: str | None = None
    clause_no: str | None = None
    page_from: int
    page_to: int
    section_title: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    verification_status: str
    is_synthetic: bool
    excerpt: str


class ScoreComponentResponse(BaseModel):
    criterion: str
    points: float
    max_points: float
    fraction: float
    evidence: str


class ProjectProfileResponse(BaseModel):
    project_id: uuid.UUID
    title: str
    objective_text: str | None
    district: str
    block: str | None
    panchayat: str | None
    department: str | None
    estimated_cost: float | None
    activities: list[str]
    objectives: list[str]
    fiscal_year: str | None
    assessment_date: date


class AnalysisResponse(BaseModel):
    run_id: uuid.UUID
    project_id: uuid.UUID
    objective_summary: str
    keywords: list[str]
    constraints: list[str]
    profile: ProjectProfileResponse
    missing_inputs: list[str]
    limitations: list[str]
    model_provider: str | None
    model_name: str | None
    prompt_version: str | None


class RecommendationResponse(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    scheme_id: uuid.UUID
    scheme_version_id: uuid.UUID
    scheme_code: str
    scheme_name: str
    scheme_version_no: int
    rank: int
    relevance_score: float
    score_breakdown: list[ScoreComponentResponse]
    excluded: bool
    exclusion_reason: str | None
    explanation: str | None
    effective_from: date
    effective_to: date | None
    verification_status: VerificationStatus
    is_synthetic: bool
    citations: list[CitationResponse]


class RecommendResponse(BaseModel):
    run_id: uuid.UUID
    status: RunStatus
    analysis: AnalysisResponse
    recommendations: list[RecommendationResponse]
    limitations: list[str]
    retrieval_warnings: list[str]
    model_provider: str | None
    model_name: str | None
    prompt_version: str | None


class ComparisonItemResponse(BaseModel):
    scheme_id: uuid.UUID
    scheme_version_id: uuid.UUID
    scheme_code: str
    scheme_name: str
    scheme_version_no: int
    verification_status: VerificationStatus
    effective_from: date
    effective_to: date | None
    is_synthetic: bool
    criteria: dict[str, Any]
    missing_data: list[str]


class ComparisonResponse(BaseModel):
    comparison_id: uuid.UUID
    project_id: uuid.UUID
    name: str
    created_at: datetime
    items: list[ComparisonItemResponse]
    limitations: list[str]


class ConvergenceResponse(BaseModel):
    assessment_id: uuid.UUID
    project_id: uuid.UUID
    scheme_version_a_id: uuid.UUID
    scheme_version_b_id: uuid.UUID
    scheme_code_a: str
    scheme_name_a: str
    scheme_code_b: str
    scheme_name_b: str
    outcome: ConvergenceOutcome
    rationale: str
    conditions_text: str | None
    max_combined_pct: float | None
    convergence_rule_id: uuid.UUID | None
    citation: CitationResponse | None
    limitations: list[str]
    review_required: bool


class RoadmapStageResponse(BaseModel):
    id: uuid.UUID
    sequence: int
    stage: str
    title: str
    description: str | None
    authority_name: str | None
    clause_id: uuid.UUID | None
    target_days: int | None
    status: str
    depends_on_stage_id: uuid.UUID | None


class RoadmapResponse(BaseModel):
    roadmap_id: uuid.UUID
    project_id: uuid.UUID
    version: int
    status: str
    blocked: bool
    created_at: datetime
    stages: list[RoadmapStageResponse]
    limitations: list[str]


class EnginePendingResponse(BaseModel):
    code: str
    message: str
    phase: str
