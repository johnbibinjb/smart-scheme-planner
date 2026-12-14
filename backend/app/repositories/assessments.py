"""Assessment run reads (writes belong to the Phase 4 evaluator)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalogue import SchemeVersion
from app.models.rules import (
    AssessmentMissingItem,
    AssessmentRun,
    CheckResult,
    OfficerReview,
    Rule,
)


class AssessmentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_runs(
        self,
        *,
        page: int,
        page_size: int,
        project_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> tuple[list[AssessmentRun], int]:
        conditions = []
        if project_id is not None:
            conditions.append(AssessmentRun.project_id == project_id)
        if status is not None:
            conditions.append(AssessmentRun.status == status)

        total = self.session.scalar(
            select(func.count()).select_from(AssessmentRun).where(*conditions)
        ) or 0
        statement = (
            select(AssessmentRun)
            .where(*conditions)
            .options(
                selectinload(AssessmentRun.project),
                selectinload(AssessmentRun.scheme_version).selectinload(
                    SchemeVersion.scheme
                ),
            )
            .order_by(AssessmentRun.created_at.desc(), AssessmentRun.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list(self.session.scalars(statement).unique().all())
        return rows, total

    def get(self, assessment_id: uuid.UUID) -> AssessmentRun | None:
        statement = (
            select(AssessmentRun)
            .where(AssessmentRun.id == assessment_id)
            .options(
                selectinload(AssessmentRun.project),
                selectinload(AssessmentRun.scheme_version).selectinload(
                    SchemeVersion.scheme
                ),
                selectinload(AssessmentRun.guideline_document),
                selectinload(AssessmentRun.rule_set),
                selectinload(AssessmentRun.results).selectinload(CheckResult.rule),
                selectinload(AssessmentRun.results).selectinload(CheckResult.clause),
                selectinload(AssessmentRun.results).selectinload(
                    CheckResult.evidence_document
                ),
                selectinload(AssessmentRun.missing_items).selectinload(
                    AssessmentMissingItem.rule
                ),
                selectinload(AssessmentRun.reviews).selectinload(OfficerReview.reviewer),
            )
        )
        return self.session.scalars(statement).unique().one_or_none()

    def get_rule(self, rule_id: uuid.UUID) -> Rule | None:
        return self.session.get(Rule, rule_id)
