"""Project persistence and safe list queries."""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.identity import Block, Department, District, Panchayat
from app.models.projects import (
    Project,
    ProjectActivity,
    ProjectBudget,
    ProjectDocument,
    ProjectLocation,
    ProjectObjective,
    ProjectStatusHistory,
)

SortField = Literal["created_at", "updated_at", "title", "code", "status"]


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _detail_options():
        return (
            selectinload(Project.objectives),
            selectinload(Project.activities),
            selectinload(Project.budgets),
            selectinload(Project.locations),
            selectinload(Project.status_history),
            selectinload(Project.district),
            selectinload(Project.block),
            selectinload(Project.panchayat),
            selectinload(Project.department),
            selectinload(Project.creator),
        )

    def get(self, project_id: uuid.UUID, *, lock: bool = False) -> Project | None:
        statement = (
            select(Project)
            .where(Project.id == project_id)
            .options(*self._detail_options())
        )
        if lock:
            statement = statement.with_for_update()
        return self.session.scalars(statement).unique().one_or_none()

    def list(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
        district_id: uuid.UUID | None = None,
        search: str | None = None,
        sort: SortField = "updated_at",
        order: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[Project], int]:
        conditions = []
        if status:
            conditions.append(Project.status == status)
        if district_id:
            conditions.append(Project.district_id == district_id)
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(or_(Project.title.ilike(pattern), Project.code.ilike(pattern)))

        total = self.session.scalar(
            select(func.count()).select_from(Project).where(*conditions)
        ) or 0

        sort_column = {
            "created_at": Project.created_at,
            "updated_at": Project.updated_at,
            "title": Project.title,
            "code": Project.code,
            "status": Project.status,
        }[sort]
        ordering = sort_column.asc() if order == "asc" else sort_column.desc()

        statement = (
            select(Project)
            .where(*conditions)
            .options(*self._detail_options())
            .order_by(ordering, Project.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list(self.session.scalars(statement).unique().all())
        return rows, total

    def add(self, project: Project) -> Project:
        self.session.add(project)
        self.session.flush()
        return project

    def delete(self, project: Project) -> None:
        self.session.delete(project)
        self.session.flush()

    def code_exists(self, code: str) -> bool:
        return bool(self.session.scalar(select(Project.id).where(Project.code == code)))

    def get_district(self, district_id: uuid.UUID) -> District | None:
        return self.session.get(District, district_id)

    def get_block(self, block_id: uuid.UUID) -> Block | None:
        return self.session.get(Block, block_id)

    def get_panchayat(self, panchayat_id: uuid.UUID) -> Panchayat | None:
        return self.session.get(Panchayat, panchayat_id)

    def get_department(self, department_id: uuid.UUID) -> Department | None:
        return self.session.get(Department, department_id)

    def document_counts(self, project_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not project_ids:
            return {}
        rows = self.session.execute(
            select(ProjectDocument.project_id, func.count())
            .where(ProjectDocument.project_id.in_(project_ids))
            .group_by(ProjectDocument.project_id)
        ).all()
        return {row[0]: int(row[1]) for row in rows}

    def replace_objectives(
        self, project: Project, objectives: list[dict[str, object]]
    ) -> None:
        project.objectives.clear()
        for item in objectives:
            project.objectives.append(ProjectObjective(**item))

    def replace_activities(
        self, project: Project, activities: list[dict[str, object]]
    ) -> None:
        project.activities.clear()
        for item in activities:
            project.activities.append(ProjectActivity(**item))

    def replace_budgets(self, project: Project, budgets: list[dict[str, object]]) -> None:
        project.budgets.clear()
        for item in budgets:
            project.budgets.append(ProjectBudget(**item))

    def replace_location(self, project: Project, location: dict[str, object] | None) -> None:
        project.locations.clear()
        if location:
            project.locations.append(ProjectLocation(**location))

    def add_status_history(
        self,
        project: Project,
        *,
        from_status: str | None,
        to_status: str,
        changed_by: uuid.UUID,
        note: str | None = None,
    ) -> ProjectStatusHistory:
        entry = ProjectStatusHistory(
            project_id=project.id,
            from_status=from_status,
            to_status=to_status,
            changed_by=changed_by,
            note=note,
        )
        # Append through the relationship so an already-loaded project response
        # includes the new transition without a second manual refresh.
        project.status_history.append(entry)
        return entry

    def document_checksum_exists(self, project_id: uuid.UUID, checksum: str) -> bool:
        return bool(
            self.session.scalar(
                select(ProjectDocument.id).where(
                    ProjectDocument.project_id == project_id,
                    ProjectDocument.checksum_sha256 == checksum,
                )
            )
        )
