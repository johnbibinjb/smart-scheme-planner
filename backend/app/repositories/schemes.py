"""Verified scheme catalogue queries."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalogue import (
    Scheme,
    SchemeAuthority,
    SchemeCategory,
    SchemeCategoryLink,
    SchemeTimelineStage,
    SchemeVersion,
)
from app.models.enums import VerificationStatus


class SchemeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _current_versions(on_date: date):
        return (
            select(
                SchemeVersion.scheme_id.label("scheme_id"),
                func.max(SchemeVersion.version_no).label("version_no"),
            )
            .where(
                SchemeVersion.verification_status == VerificationStatus.VERIFIED,
                SchemeVersion.effective_from <= on_date,
                or_(SchemeVersion.effective_to.is_(None), SchemeVersion.effective_to > on_date),
            )
            .group_by(SchemeVersion.scheme_id)
            .subquery()
        )

    @staticmethod
    def _detail_options():
        return (
            selectinload(SchemeVersion.scheme)
            .selectinload(Scheme.category_links)
            .selectinload(SchemeCategoryLink.category),
            selectinload(SchemeVersion.source_record),
            selectinload(SchemeVersion.guideline_documents),
            selectinload(SchemeVersion.eligibility_criteria),
            selectinload(SchemeVersion.permitted_activities),
            selectinload(SchemeVersion.restrictions),
            selectinload(SchemeVersion.funding_conditions),
            selectinload(SchemeVersion.required_documents),
            selectinload(SchemeVersion.authority_links).selectinload(SchemeAuthority.authority),
            selectinload(SchemeVersion.timeline_stages).selectinload(
                SchemeTimelineStage.authority
            ),
        )

    def list_current(
        self,
        *,
        on_date: date,
        page: int,
        page_size: int,
        search: str | None = None,
        level: str | None = None,
        category: str | None = None,
        theme: str | None = None,
        department_id: uuid.UUID | None = None,
    ) -> tuple[list[SchemeVersion], int]:
        current = self._current_versions(on_date)
        conditions = [Scheme.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    Scheme.name.ilike(pattern),
                    Scheme.code.ilike(pattern),
                    Scheme.theme.ilike(pattern),
                )
            )
        if level:
            conditions.append(Scheme.scheme_level == level)
        if theme:
            conditions.append(Scheme.theme.ilike(f"%{theme.strip()}%"))
        if department_id:
            conditions.append(Scheme.sponsoring_department_id == department_id)
        if category:
            conditions.append(
                Scheme.category_links.any(
                    SchemeCategoryLink.category.has(SchemeCategory.code == category)
                )
            )

        base = (
            select(SchemeVersion)
            .join(
                current,
                and_(
                    current.c.scheme_id == SchemeVersion.scheme_id,
                    current.c.version_no == SchemeVersion.version_no,
                ),
            )
            .join(Scheme, Scheme.id == SchemeVersion.scheme_id)
            .where(*conditions)
        )
        total = self.session.scalar(
            select(func.count()).select_from(base.subquery())
        ) or 0
        rows = list(
            self.session.scalars(
                base.order_by(Scheme.name.asc(), Scheme.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
                .options(
                    selectinload(SchemeVersion.scheme)
                    .selectinload(Scheme.category_links)
                    .selectinload(SchemeCategoryLink.category),
                    selectinload(SchemeVersion.source_record),
                )
            ).all()
        )
        return rows, total

    def get_current(self, scheme_id: uuid.UUID, *, on_date: date) -> SchemeVersion | None:
        current = self._current_versions(on_date)
        statement = (
            select(SchemeVersion)
            .join(
                current,
                and_(
                    current.c.scheme_id == SchemeVersion.scheme_id,
                    current.c.version_no == SchemeVersion.version_no,
                ),
            )
            .where(SchemeVersion.scheme_id == scheme_id)
            .options(*self._detail_options())
        )
        return self.session.scalars(statement).unique().one_or_none()

    def get_version(self, version_id: uuid.UUID) -> SchemeVersion | None:
        statement = (
            select(SchemeVersion)
            .where(SchemeVersion.id == version_id)
            .options(*self._detail_options())
        )
        return self.session.scalars(statement).unique().one_or_none()

    def list_categories(self) -> list[SchemeCategory]:
        return list(self.session.scalars(select(SchemeCategory).order_by(SchemeCategory.name)).all())
