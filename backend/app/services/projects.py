"""Project application service.

Authorization is enforced here before SQL, and again by RLS. The service owns
state transitions, location hierarchy checks, nested project structure, and
audit events; route handlers stay thin.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, PermissionDenied, UnprocessableEntity
from app.models.enums import ProjectStatus
from app.models.projects import (
    Project,
    ProjectActivity,
    ProjectBudget,
    ProjectDocument,
    ProjectLocation,
    ProjectObjective,
)
from app.repositories.audit import AuditRepository
from app.repositories.projects import ProjectRepository, SortField
from app.schemas.common import Page
from app.schemas.projects import (
    DepartmentRef,
    LocationRef,
    ProjectActivityResponse,
    ProjectBudgetResponse,
    ProjectCreate,
    ProjectLocationResponse,
    ProjectObjectiveResponse,
    ProjectResponse,
    ProjectStatusHistoryResponse,
    ProjectUpdate,
)
from app.security.principal import Principal

EDITABLE_STATUSES = {ProjectStatus.DRAFT, ProjectStatus.PLANNING}
ALLOWED_TRANSITIONS: dict[ProjectStatus, set[ProjectStatus]] = {
    ProjectStatus.DRAFT: {ProjectStatus.PLANNING, ProjectStatus.ARCHIVED},
    ProjectStatus.PLANNING: {
        ProjectStatus.DRAFT,
        ProjectStatus.COMPLIANCE_REVIEW,
        ProjectStatus.ARCHIVED,
    },
    ProjectStatus.COMPLIANCE_REVIEW: {
        ProjectStatus.PLANNING,
        ProjectStatus.ROADMAP_READY,
        ProjectStatus.ARCHIVED,
    },
    ProjectStatus.ROADMAP_READY: {ProjectStatus.COMPLIANCE_REVIEW, ProjectStatus.ARCHIVED},
    ProjectStatus.ARCHIVED: set(),
}


class ProjectService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = ProjectRepository(session)
        self.audit = AuditRepository(session)

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def get(self, principal: Principal, project_id: uuid.UUID) -> ProjectResponse:
        project = self.repository.get(project_id)
        if project is None or not self._in_scope(principal, project):
            raise NotFound("Project not found")
        counts = self.repository.document_counts([project.id])
        return self._to_response(project, counts.get(project.id, 0))

    def list(
        self,
        principal: Principal,
        *,
        page: int,
        page_size: int,
        status: str | None,
        district_id: uuid.UUID | None,
        search: str | None,
        sort: SortField,
        order: str,
    ) -> Page[ProjectResponse]:
        rows, total = self.repository.list(
            page=page,
            page_size=page_size,
            status=status,
            district_id=district_id,
            search=search,
            sort=sort,
            order="asc" if order == "asc" else "desc",
        )
        counts = self.repository.document_counts([row.id for row in rows])
        items = [self._to_response(row, counts.get(row.id, 0)) for row in rows]
        return Page(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=(total + page_size - 1) // page_size if total else 0,
        )

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------
    def create(
        self,
        principal: Principal,
        payload: ProjectCreate,
        *,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> ProjectResponse:
        if not principal.has_capability("projects:write"):
            raise PermissionDenied("Your role cannot create projects")
        if not principal.can_access_scope(
            payload.district_id, payload.block_id, payload.panchayat_id
        ):
            raise PermissionDenied("The project location is outside your authorized scope")

        location = self._validate_location(
            payload.district_id, payload.block_id, payload.panchayat_id
        )
        self._validate_department(payload.department_id)
        self._validate_budget(payload.estimated_cost, payload.budgets)

        code = payload.code or self._generate_code(location.code)
        if self.repository.code_exists(code):
            raise UnprocessableEntity(
                "A project with this code already exists", details={"field": "code"}
            )

        project = Project(
            code=code,
            title=payload.title.strip(),
            objective_text=payload.objective_text,
            department_id=payload.department_id,
            district_id=payload.district_id,
            block_id=payload.block_id,
            panchayat_id=payload.panchayat_id,
            status=ProjectStatus.DRAFT,
            estimated_cost=payload.estimated_cost,
            fiscal_year=payload.fiscal_year,
            created_by=principal.user_id,
        )
        project.objectives = [
            ProjectObjective(**self._objective_dict(item)) for item in payload.objectives
        ]
        project.activities = [
            ProjectActivity(**self._activity_dict(item)) for item in payload.activities
        ]
        project.budgets = [
            ProjectBudget(**self._budget_dict(item)) for item in payload.budgets
        ]
        if payload.location:
            project.locations = [ProjectLocation(**payload.location.model_dump())]
        self.repository.add(project)
        self.repository.add_status_history(
            project,
            from_status=None,
            to_status=ProjectStatus.DRAFT.value,
            changed_by=principal.user_id,
            note="Project created",
        )
        self.audit.record(
            action="project.created",
            actor_user_id=principal.user_id,
            entity_type="project",
            entity_id=project.id,
            after={"code": project.code, "title": project.title, "status": project.status.value},
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        self.session.flush()
        return self.get(principal, project.id)

    def update(
        self,
        principal: Principal,
        project_id: uuid.UUID,
        payload: ProjectUpdate,
        *,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> ProjectResponse:
        if not principal.has_capability("projects:write"):
            raise PermissionDenied("Your role cannot edit projects")
        project = self.repository.get(project_id, lock=True)
        if project is None or not self._in_scope(principal, project):
            raise NotFound("Project not found")
        if project.status not in EDITABLE_STATUSES:
            raise UnprocessableEntity(
                "This project is read-only in its current state",
                details={"status": project.status.value},
            )

        before = {
            "title": project.title,
            "status": project.status.value,
            "estimated_cost": str(project.estimated_cost) if project.estimated_cost else None,
        }
        fields = payload.model_fields_set

        district_id = payload.district_id or project.district_id
        block_id = payload.block_id if "block_id" in fields else project.block_id
        panchayat_id = payload.panchayat_id if "panchayat_id" in fields else project.panchayat_id
        if not principal.can_access_scope(district_id, block_id, panchayat_id):
            raise PermissionDenied("The project location is outside your authorized scope")
        self._validate_location(district_id, block_id, panchayat_id)

        if "department_id" in fields:
            self._validate_department(payload.department_id)

        estimated_cost = (
            payload.estimated_cost if "estimated_cost" in fields else project.estimated_cost
        )
        budgets = payload.budgets
        if budgets is not None:
            self._validate_budget(estimated_cost, budgets)
        elif estimated_cost is not None and project.budgets:
            existing_total = sum((budget.amount for budget in project.budgets), Decimal(0))
            if existing_total > estimated_cost:
                raise UnprocessableEntity(
                    "Estimated cost cannot be lower than the sum of budget components"
                )

        if payload.title is not None:
            project.title = payload.title.strip()
        if "objective_text" in fields:
            project.objective_text = payload.objective_text
        if "department_id" in fields:
            project.department_id = payload.department_id
        project.district_id = district_id
        project.block_id = block_id
        project.panchayat_id = panchayat_id
        if "estimated_cost" in fields:
            project.estimated_cost = payload.estimated_cost
        if "fiscal_year" in fields:
            project.fiscal_year = payload.fiscal_year

        if payload.objectives is not None:
            project.objectives.clear()
            self.session.flush()
            project.objectives.extend(
                ProjectObjective(**self._objective_dict(item)) for item in payload.objectives
            )
        if payload.activities is not None:
            project.activities.clear()
            self.session.flush()
            project.activities.extend(
                ProjectActivity(**self._activity_dict(item)) for item in payload.activities
            )
        if payload.budgets is not None:
            project.budgets.clear()
            self.session.flush()
            project.budgets.extend(
                ProjectBudget(**self._budget_dict(item)) for item in payload.budgets
            )
        if "location" in fields:
            project.locations.clear()
            self.session.flush()
            if payload.location:
                project.locations.append(ProjectLocation(**payload.location.model_dump()))

        if payload.status is not None and payload.status != project.status:
            self._transition(project, payload.status, principal)

        self.audit.record(
            action="project.updated",
            actor_user_id=principal.user_id,
            entity_type="project",
            entity_id=project.id,
            before=before,
            after={
                "title": project.title,
                "status": project.status.value,
                "estimated_cost": (
                    str(project.estimated_cost) if project.estimated_cost else None
                ),
            },
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        self.session.flush()
        return self.get(principal, project.id)

    def delete(
        self,
        principal: Principal,
        project_id: uuid.UUID,
        *,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> None:
        if not principal.has_capability("projects:delete"):
            raise PermissionDenied("Only an administrator can delete a project")
        project = self.repository.get(project_id, lock=True)
        if project is None:
            raise NotFound("Project not found")
        self.audit.record(
            action="project.deleted",
            actor_user_id=principal.user_id,
            entity_type="project",
            entity_id=project.id,
            before={"code": project.code, "title": project.title, "status": project.status.value},
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        self.repository.delete(project)

    # ------------------------------------------------------------------
    # Validation and mapping
    # ------------------------------------------------------------------
    def _transition(
        self, project: Project, target: ProjectStatus, principal: Principal
    ) -> None:
        if target not in ALLOWED_TRANSITIONS.get(project.status, set()):
            raise UnprocessableEntity(
                f"Status cannot move from {project.status.value} to {target.value}",
                details={"from": project.status.value, "to": target.value},
            )
        previous = project.status
        project.status = target
        self.repository.add_status_history(
            project,
            from_status=previous.value,
            to_status=target.value,
            changed_by=principal.user_id,
            note="Status updated",
        )

    def _validate_location(
        self,
        district_id: uuid.UUID,
        block_id: uuid.UUID | None,
        panchayat_id: uuid.UUID | None,
    ) -> object:
        district = self.repository.get_district(district_id)
        if district is None:
            raise UnprocessableEntity("Unknown district", details={"field": "district_id"})
        if panchayat_id is not None and block_id is None:
            raise UnprocessableEntity(
                "A panchayat project must also name its block",
                details={"field": "block_id"},
            )
        if block_id is not None:
            block = self.repository.get_block(block_id)
            if block is None or block.district_id != district_id:
                raise UnprocessableEntity(
                    "The block does not belong to the selected district",
                    details={"field": "block_id"},
                )
        if panchayat_id is not None:
            panchayat = self.repository.get_panchayat(panchayat_id)
            if panchayat is None or panchayat.block_id != block_id:
                raise UnprocessableEntity(
                    "The panchayat does not belong to the selected block",
                    details={"field": "panchayat_id"},
                )
        return district

    def _validate_department(self, department_id: uuid.UUID | None) -> None:
        if department_id is not None and self.repository.get_department(department_id) is None:
            raise UnprocessableEntity("Unknown department", details={"field": "department_id"})

    @staticmethod
    def _validate_budget(estimated_cost: Decimal | None, budgets: list) -> None:
        if estimated_cost is not None and budgets:
            total = sum((budget.amount for budget in budgets), Decimal(0))
            if total > estimated_cost:
                raise UnprocessableEntity(
                    "Budget components cannot exceed the estimated project cost"
                )

    def _generate_code(self, district_code: str) -> str:
        year = date.today().year
        for _ in range(5):
            candidate = f"SW/{district_code}/{year}/{uuid.uuid4().hex[:8].upper()}"
            if not self.repository.code_exists(candidate):
                return candidate
        raise UnprocessableEntity("Could not allocate a unique project code; supply one")

    @staticmethod
    def _in_scope(principal: Principal, project: Project) -> bool:
        return principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        )

    @staticmethod
    def _objective_dict(item) -> dict:
        return item.model_dump()

    @staticmethod
    def _activity_dict(item) -> dict:
        return item.model_dump()

    @staticmethod
    def _budget_dict(item) -> dict:
        return item.model_dump()

    @staticmethod
    def _to_response(project: Project, documents_count: int) -> ProjectResponse:
        location = project.locations[0] if project.locations else None
        history = sorted(project.status_history, key=lambda row: row.changed_at)
        return ProjectResponse(
            id=project.id,
            code=project.code,
            title=project.title,
            objective_text=project.objective_text,
            status=project.status,
            estimated_cost=project.estimated_cost,
            fiscal_year=project.fiscal_year,
            district=LocationRef(
                id=project.district.id,
                code=project.district.code,
                name=project.district.name,
            ),
            block=(
                LocationRef(id=project.block.id, code=project.block.code, name=project.block.name)
                if project.block
                else None
            ),
            panchayat=(
                LocationRef(
                    id=project.panchayat.id,
                    code=project.panchayat.code,
                    name=project.panchayat.name,
                )
                if project.panchayat
                else None
            ),
            department=(
                DepartmentRef(
                    id=project.department.id,
                    code=project.department.code,
                    name=project.department.name,
                )
                if project.department
                else None
            ),
            created_by=project.created_by,
            created_by_name=project.creator.full_name,
            created_at=project.created_at,
            updated_at=project.updated_at,
            objectives=[
                ProjectObjectiveResponse.model_validate(row) for row in project.objectives
            ],
            activities=[
                ProjectActivityResponse.model_validate(row) for row in project.activities
            ],
            budgets=[ProjectBudgetResponse.model_validate(row) for row in project.budgets],
            location=(
                ProjectLocationResponse.model_validate(location) if location else None
            ),
            status_history=[
                ProjectStatusHistoryResponse.model_validate(row) for row in history
            ],
            documents_count=documents_count,
        )


def project_document_count(session: Session, project_id: uuid.UUID) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(ProjectDocument)
            .where(ProjectDocument.project_id == project_id)
        )
        or 0
    )
