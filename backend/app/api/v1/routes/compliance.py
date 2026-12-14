"""Compliance endpoints: deterministic assessment, officer review and reports.

The rule evaluator is authoritative. Gemini explanations are advisory, are
stored separately, and can never change a stored PASS/FAIL/PENDING status.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.dependencies import CurrentAuth, require_capability
from app.models.enums import RunStatus
from app.schemas.common import Page
from app.schemas.compliance import (
    AssessmentResponse,
    AssessmentSummaryResponse,
    AssessRequest,
    OfficerReviewRequest,
    OfficerReviewResponse,
    ReportResponse,
)
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime, get_ai_runtime
from app.services.assessment_engine import AssessmentEngineService
from app.services.compliance import ComplianceService

router = APIRouter(prefix="/compliance", tags=["compliance"])

ComplianceOfficer = Annotated[Principal, Depends(require_capability("compliance:run"))]


@router.post(
    "/assess",
    response_model=AssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run a deterministic compliance assessment",
    description=(
        "Loads one verified, effective rule set and evaluates every rule. Missing "
        "facts, documents or approvals produce PENDING results and typed missing "
        "items; they are never treated as a pass. The stored run is returned."
    ),
)
def assess(
    payload: AssessRequest,
    context: CurrentAuth,
    _: ComplianceOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
    request: Request,
) -> AssessmentResponse:
    return AssessmentEngineService(context.session, runtime).assess(
        context.principal,
        project_id=payload.project_id,
        scheme_version_id=payload.scheme_version_id,
        guideline_document_id=payload.guideline_document_id,
        rule_set_id=payload.rule_set_id,
        assessment_date=payload.assessment_date,
        request_id=context.request_id,
    )


@router.get(
    "/assessments",
    response_model=Page[AssessmentSummaryResponse],
    summary="List stored compliance assessment runs",
    description=(
        "Real persisted runs only, scoped by project RLS. No summary verdict is "
        "derived; callers open a run to see its PASS/FAIL/PENDING results."
    ),
)
def list_assessments(
    context: CurrentAuth,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    project_id: uuid.UUID | None = None,
    status_filter: Annotated[RunStatus | None, Query(alias="status")] = None,
) -> Page[AssessmentSummaryResponse]:
    return ComplianceService(context.session).list(
        context.principal,
        page=page,
        page_size=page_size,
        project_id=project_id,
        status=status_filter.value if status_filter else None,
    )


@router.get(
    "/assessments/{assessment_id}",
    response_model=AssessmentResponse,
    summary="Get a stored assessment run with results and missing items",
    description=(
        "Returns real persisted results only. Actor scope is enforced before the "
        "run is returned, and 404 is used for out-of-scope identifiers."
    ),
)
def get_assessment(assessment_id: uuid.UUID, context: CurrentAuth) -> AssessmentResponse:
    return ComplianceService(context.session).get(context.principal, assessment_id)


@router.post(
    "/assessments/{assessment_id}/reviews",
    response_model=OfficerReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an officer review of an assessment",
    description=(
        "The review is stored alongside the deterministic results. Disagreement is "
        "recorded for human review and does not rewrite a rule result."
    ),
)
def review_assessment(
    assessment_id: uuid.UUID,
    payload: OfficerReviewRequest,
    context: CurrentAuth,
    _: ComplianceOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> OfficerReviewResponse:
    return AssessmentEngineService(context.session, runtime).review(
        context.principal,
        assessment_id=assessment_id,
        note=payload.note,
        disagrees_with_result=payload.disagrees_with_result,
        request_id=context.request_id,
    )


@router.get(
    "/assessments/{assessment_id}/report",
    response_model=ReportResponse,
    summary="Generate a compliance report from a completed run",
    description=(
        "Builds an immutable draft snapshot of the deterministic results, missing "
        "items, guideline identity and officer reviews. It grants no approval."
    ),
)
def get_assessment_report(
    assessment_id: uuid.UUID,
    context: CurrentAuth,
    _: ComplianceOfficer,
    runtime: Annotated[AIRuntime, Depends(get_ai_runtime)],
) -> ReportResponse:
    return AssessmentEngineService(context.session, runtime).generate_report(
        context.principal,
        assessment_id=assessment_id,
        request_id=context.request_id,
    )
