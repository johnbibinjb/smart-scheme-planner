"""Scheme Planning Engine endpoints (Engine A).

Ranking, comparison, convergence and roadmap assembly are deterministic. Gemini
may summarise requirements, but the API never presents a relevance score as an
eligibility approval or a convergence outcome without a verified rule.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.core.dependencies import CurrentAuth, get_app_settings, require_capability
from app.schemas.planning import (
    AnalysisResponse,
    AnalyzeRequest,
    CompareRequest,
    ComparisonResponse,
    ConvergenceRequest,
    ConvergenceResponse,
    RecommendRequest,
    RecommendResponse,
    RoadmapRequest,
    RoadmapResponse,
)
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime, get_ai_runtime
from app.services.planning import PlanningService

router = APIRouter(prefix="/planning", tags=["planning"])

PlanningOfficer = Annotated[Principal, Depends(require_capability("planning:run"))]


def _service(
    context: CurrentAuth,
    runtime: AIRuntime,
    settings: Settings,
) -> PlanningService:
    return PlanningService(
        context.session,
        runtime,
        allow_synthetic=settings.app_env != "production",
    )


@router.post(
    "/analyze",
    response_model=AnalysisResponse,
    summary="Extract project planning requirements",
    description=(
        "Builds a traceable requirement profile from the project record and any "
        "reviewed facts. A configured Gemini model may summarise the description; "
        "the summary is advisory and never an eligibility decision."
    ),
)
def analyze(
    payload: AnalyzeRequest,
    context: CurrentAuth,
    _: PlanningOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AnalysisResponse:
    return _service(context, runtime, settings).analyze(
        context.principal,
        project_id=payload.project_id,
        description=payload.description,
        assessment_date=payload.assessment_date,
        request_id=context.request_id,
    )


@router.post(
    "/recommend",
    response_model=RecommendResponse,
    summary="Recommend candidate schemes with evidence",
    description=(
        "Scores only verified, effective scheme versions from the catalogue. A "
        "candidate is excluded only when a verified mandatory rule evaluates to a "
        "deterministic FAIL. Relevance scores are planning aids, not approvals."
    ),
)
def recommend(
    payload: RecommendRequest,
    context: CurrentAuth,
    _: PlanningOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> RecommendResponse:
    return _service(context, runtime, settings).recommend(
        context.principal,
        project_id=payload.project_id,
        limit=payload.limit,
        assessment_date=payload.assessment_date,
        request_id=context.request_id,
    )


@router.post(
    "/compare",
    response_model=ComparisonResponse,
    summary="Compare scheme conditions",
    description=(
        "Reproduces recorded eligibility, funding, activity, restriction, document "
        "and timeline data for the selected verified versions. Empty groups are "
        "reported as missing data, not as absent requirements."
    ),
)
def compare(
    payload: CompareRequest,
    context: CurrentAuth,
    _: PlanningOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ComparisonResponse:
    return _service(context, runtime, settings).compare(
        context.principal,
        project_id=payload.project_id,
        scheme_version_ids=payload.scheme_version_ids,
        request_id=context.request_id,
    )


@router.post(
    "/convergence",
    response_model=ConvergenceResponse,
    summary="Assess whether scheme convergence is permitted",
    description=(
        "Uses only verified convergence rules for the exact scheme-version pair. "
        "No rule means INSUFFICIENT_EVIDENCE, never an assumed permission."
    ),
)
def convergence(
    payload: ConvergenceRequest,
    context: CurrentAuth,
    _: PlanningOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ConvergenceResponse:
    return _service(context, runtime, settings).convergence(
        context.principal,
        project_id=payload.project_id,
        scheme_version_ids=payload.scheme_version_ids,
        combined_funding_pct=payload.combined_funding_pct,
        conditions_confirmed=payload.conditions_confirmed,
        request_id=context.request_id,
    )


@router.post(
    "/roadmap",
    response_model=RoadmapResponse,
    summary="Build a draft implementation roadmap",
    description=(
        "Assembles a draft roadmap from recorded timeline stages and required "
        "documents. Prohibited convergence blocks the draft. The roadmap is not an "
        "approval and does not invent authorities or durations."
    ),
)
def roadmap(
    payload: RoadmapRequest,
    context: CurrentAuth,
    _: PlanningOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> RoadmapResponse:
    return _service(context, runtime, settings).roadmap(
        context.principal,
        project_id=payload.project_id,
        scheme_version_ids=payload.scheme_version_ids,
        request_id=context.request_id,
    )
