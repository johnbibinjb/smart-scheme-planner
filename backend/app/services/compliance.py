"""Read-only compliance assessment access.

The deterministic assessment service writes runs and results
(``app.services.assessment_engine``); this service exposes the stable read
contract for assessment history and detail.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.errors import NotFound, PermissionDenied
from app.repositories.assessments import AssessmentRepository
from app.schemas.common import Page
from app.schemas.compliance import (
    AssessmentResponse,
    AssessmentSummaryResponse,
    CheckResultResponse,
    MissingItemResponse,
    OfficerReviewResponse,
)
from app.security.principal import Principal


class ComplianceService:
    def __init__(self, session: Session) -> None:
        self.repository = AssessmentRepository(session)

    def list(
        self,
        principal: Principal,
        *,
        page: int,
        page_size: int,
        project_id: uuid.UUID | None,
        status: str | None,
    ) -> Page[AssessmentSummaryResponse]:
        if not (
            principal.has_capability("compliance:run")
            or principal.has_capability("reports:read")
        ):
            raise PermissionDenied("Your role cannot view compliance assessments")
        rows, total = self.repository.list_runs(
            page=page, page_size=page_size, project_id=project_id, status=status
        )
        items = [
            AssessmentSummaryResponse(
                id=run.id,
                project_id=run.project_id,
                project_title=run.project.title,
                scheme_version_id=run.scheme_version_id,
                scheme_code=run.scheme_version.scheme.code,
                scheme_name=run.scheme_version.scheme.name,
                scheme_version_no=run.scheme_version.version_no,
                status=run.status,
                evidence_sufficiency=run.evidence_sufficiency,
                created_at=run.created_at,
                completed_at=run.completed_at,
            )
            for run in rows
            if principal.can_access_scope(
                run.project.district_id,
                run.project.block_id,
                run.project.panchayat_id,
            )
        ]
        return Page(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=(total + page_size - 1) // page_size if total else 0,
        )

    def get(self, principal: Principal, assessment_id: uuid.UUID) -> AssessmentResponse:
        if not (
            principal.has_capability("compliance:run")
            or principal.has_capability("reports:read")
        ):
            raise PermissionDenied("Your role cannot view compliance assessments")
        run = self.repository.get(assessment_id)
        if run is None:
            raise NotFound("Assessment not found")
        project = run.project
        if not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Assessment not found")

        return AssessmentResponse(
            id=run.id,
            project_id=run.project_id,
            project_title=project.title,
            scheme_version_id=run.scheme_version_id,
            scheme_code=run.scheme_version.scheme.code,
            scheme_name=run.scheme_version.scheme.name,
            scheme_version_no=run.scheme_version.version_no,
            rule_set_id=run.rule_set_id,
            guideline_document_id=run.guideline_document_id,
            status=run.status,
            evidence_sufficiency=run.evidence_sufficiency,
            model_provider=run.model_provider,
            model_name=run.model_name,
            prompt_version=run.prompt_version,
            initiated_by=run.initiated_by,
            started_at=run.started_at,
            completed_at=run.completed_at,
            created_at=run.created_at,
            results=[
                CheckResultResponse(
                    id=result.id,
                    rule_id=result.rule_id,
                    rule_code=result.rule.rule_code,
                    category=result.rule.category,
                    severity=result.rule.severity,
                    title=result.rule.title,
                    status=result.status,
                    reason=result.reason,
                    inputs_used=result.inputs_used,
                    clause_id=result.clause_id,
                    clause_no=result.clause.clause_no if result.clause else None,
                    evidence_document_id=result.evidence_document_id,
                    evidence_page_no=result.evidence_page_no,
                    explanation=result.explanation,
                )
                for result in sorted(run.results, key=lambda row: row.rule.rule_code)
            ],
            missing_items=[
                MissingItemResponse(
                    id=item.id,
                    item_type=item.item_type,
                    description=item.description,
                    rule_id=item.rule_id,
                    required_document_code=item.required_document_code,
                    corrective_action=item.corrective_action,
                    priority=item.priority,
                )
                for item in sorted(run.missing_items, key=lambda row: (row.priority, row.description))
            ],
            reviews=[
                OfficerReviewResponse(
                    id=review.id,
                    reviewer_id=review.reviewer_id,
                    reviewer_name=review.reviewer.full_name if review.reviewer else None,
                    note=review.note,
                    disagrees_with_result=review.disagrees_with_result,
                    created_at=review.created_at,
                )
                for review in sorted(run.reviews, key=lambda row: row.created_at)
            ],
        )
