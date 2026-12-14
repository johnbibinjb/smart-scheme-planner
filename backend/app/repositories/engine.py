"""Read queries used by the Phase 4 planning and compliance engines."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalogue import (
    ConvergenceRule,
    DocumentChunk,
    EligibilityCriterion,
    GuidelineClause,
    GuidelineDocument,
    Scheme,
    SchemeCategoryLink,
    SchemeTimelineStage,
    SchemeVersion,
)
from app.models.enums import VerificationStatus
from app.models.planning import Roadmap
from app.models.rules import Rule, RuleSet


class EngineRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Catalogue
    # ------------------------------------------------------------------
    def list_verified_versions(
        self, *, on_date: date, limit: int = 50
    ) -> list[SchemeVersion]:
        """Return one current verified version per scheme, effective on the date.

        Effective ranges are half-open (``effective_from <= on_date <
        effective_to``), matching the catalogue repository and
        docs/business-rules/data-authority-policy.md. Returning every verified
        version would rank the same scheme several times and could surface a
        superseded version as a recommendation.
        """

        current = (
            select(
                SchemeVersion.scheme_id.label("scheme_id"),
                func.max(SchemeVersion.version_no).label("version_no"),
            )
            .where(
                SchemeVersion.verification_status == VerificationStatus.VERIFIED,
                SchemeVersion.effective_from <= on_date,
                or_(
                    SchemeVersion.effective_to.is_(None),
                    SchemeVersion.effective_to > on_date,
                ),
            )
            .group_by(SchemeVersion.scheme_id)
            .subquery()
        )
        statement = (
            select(SchemeVersion)
            .join(
                current,
                and_(
                    current.c.scheme_id == SchemeVersion.scheme_id,
                    current.c.version_no == SchemeVersion.version_no,
                ),
            )
            .join(Scheme, Scheme.id == SchemeVersion.scheme_id)
            .where(Scheme.is_active.is_(True))
            .order_by(Scheme.name.asc(), SchemeVersion.id.asc())
            .limit(max(1, min(limit, 100)))
            .options(*self._version_detail_options())
        )
        return list(self.session.scalars(statement).unique().all())

    def get_version(self, version_id: uuid.UUID) -> SchemeVersion | None:
        statement = (
            select(SchemeVersion)
            .where(SchemeVersion.id == version_id)
            .options(*self._version_detail_options())
        )
        return self.session.scalars(statement).unique().one_or_none()

    @staticmethod
    def _version_detail_options():
        return (
            selectinload(SchemeVersion.scheme)
            .selectinload(Scheme.category_links)
            .selectinload(SchemeCategoryLink.category),
            selectinload(SchemeVersion.scheme).selectinload(Scheme.sponsoring_department),
            selectinload(SchemeVersion.source_record),
            selectinload(SchemeVersion.guideline_documents),
            selectinload(SchemeVersion.eligibility_criteria).selectinload(
                EligibilityCriterion.rule
            ),
            selectinload(SchemeVersion.eligibility_criteria).selectinload(
                EligibilityCriterion.clause
            ),
            selectinload(SchemeVersion.permitted_activities),
            selectinload(SchemeVersion.restrictions),
            selectinload(SchemeVersion.funding_conditions),
            selectinload(SchemeVersion.required_documents),
            selectinload(SchemeVersion.timeline_stages).selectinload(
                SchemeTimelineStage.authority
            ),
        )

    # ------------------------------------------------------------------
    # Guidelines and retrieval
    # ------------------------------------------------------------------
    def get_guideline_document(self, document_id: uuid.UUID) -> GuidelineDocument | None:
        statement = (
            select(GuidelineDocument)
            .where(GuidelineDocument.id == document_id)
            .options(
                selectinload(GuidelineDocument.source_record),
                selectinload(GuidelineDocument.scheme_version).selectinload(
                    SchemeVersion.scheme
                ),
                selectinload(GuidelineDocument.clauses),
            )
        )
        return self.session.scalars(statement).unique().one_or_none()

    def verified_guideline_documents(
        self, *, scheme_version_id: uuid.UUID, on_date: date
    ) -> list[GuidelineDocument]:
        statement = (
            select(GuidelineDocument)
            .where(
                GuidelineDocument.scheme_version_id == scheme_version_id,
                GuidelineDocument.verification_status == VerificationStatus.VERIFIED,
                or_(
                    GuidelineDocument.effective_from.is_(None),
                    GuidelineDocument.effective_from <= on_date,
                ),
                or_(
                    GuidelineDocument.effective_to.is_(None),
                    GuidelineDocument.effective_to > on_date,
                ),
            )
            .order_by(GuidelineDocument.effective_from.desc().nullslast())
            .options(
                selectinload(GuidelineDocument.source_record),
                selectinload(GuidelineDocument.clauses),
            )
        )
        return list(self.session.scalars(statement).unique().all())

    def chunks_for_document(self, document_id: uuid.UUID) -> list[DocumentChunk]:
        statement = (
            select(DocumentChunk)
            .join(GuidelineClause, GuidelineClause.id == DocumentChunk.guideline_clause_id)
            .where(GuidelineClause.guideline_document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
        return list(self.session.scalars(statement).all())

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------
    def verified_rule_sets(
        self, *, scheme_version_id: uuid.UUID, on_date: date
    ) -> list[RuleSet]:
        statement = (
            select(RuleSet)
            .where(
                RuleSet.scheme_version_id == scheme_version_id,
                RuleSet.verification_status == VerificationStatus.VERIFIED,
                RuleSet.effective_from <= on_date,
                or_(RuleSet.effective_to.is_(None), RuleSet.effective_to > on_date),
            )
            .order_by(RuleSet.effective_from.desc())
            .options(*self._rule_set_options())
        )
        return list(self.session.scalars(statement).unique().all())

    def get_rule_set(self, rule_set_id: uuid.UUID) -> RuleSet | None:
        statement = (
            select(RuleSet)
            .where(RuleSet.id == rule_set_id)
            .options(*self._rule_set_options())
        )
        return self.session.scalars(statement).unique().one_or_none()

    @staticmethod
    def _rule_set_options():
        return (
            selectinload(RuleSet.scheme_version).selectinload(SchemeVersion.scheme),
            selectinload(RuleSet.rules)
            .selectinload(Rule.clause)
            .selectinload(GuidelineClause.guideline_document)
            .selectinload(GuidelineDocument.source_record),
        )

    # ------------------------------------------------------------------
    # Convergence and roadmaps
    # ------------------------------------------------------------------
    def convergence_rules(
        self, *, version_a: uuid.UUID, version_b: uuid.UUID
    ) -> list[ConvergenceRule]:
        statement = (
            select(ConvergenceRule)
            .where(
                or_(
                    and_(
                        ConvergenceRule.scheme_version_a_id == version_a,
                        ConvergenceRule.scheme_version_b_id == version_b,
                    ),
                    and_(
                        ConvergenceRule.scheme_version_a_id == version_b,
                        ConvergenceRule.scheme_version_b_id == version_a,
                    ),
                )
            )
            .order_by(ConvergenceRule.id)
            .options(
                selectinload(ConvergenceRule.clause)
                .selectinload(GuidelineClause.guideline_document)
                .selectinload(GuidelineDocument.source_record),
                selectinload(ConvergenceRule.scheme_version_a).selectinload(
                    SchemeVersion.scheme
                ),
                selectinload(ConvergenceRule.scheme_version_b).selectinload(
                    SchemeVersion.scheme
                ),
            )
        )
        return list(self.session.scalars(statement).unique().all())

    def next_roadmap_version(self, project_id: uuid.UUID) -> int:
        current = self.session.scalar(
            select(func.max(Roadmap.version)).where(Roadmap.project_id == project_id)
        )
        return int(current or 0) + 1


__all__ = ["EngineRepository"]
