"""Project CRUD routes."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.core.dependencies import CurrentAuth
from app.models.enums import ProjectStatus
from app.schemas.common import Page
from app.schemas.projects import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.projects import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get(
    "",
    response_model=Page[ProjectResponse],
    summary="List projects visible to the caller",
    description=(
        "Row Level Security additionally restricts this list to the caller's "
        "authorized districts, blocks and panchayats."
    ),
)
def list_projects(
    context: CurrentAuth,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status_filter: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    district_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    sort: Literal["created_at", "updated_at", "title", "code", "status"] = "updated_at",
    order: Literal["asc", "desc"] = "desc",
) -> Page[ProjectResponse]:
    return ProjectService(context.session).list(
        context.principal,
        page=page,
        page_size=page_size,
        status=status_filter.value if status_filter else None,
        district_id=district_id,
        search=search,
        sort=sort,
        order=order,
    )


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a development project",
    description=(
        "The project location must fall inside the caller's role scope. Codes are "
        "generated when omitted; nested objectives, activities, budgets and one "
        "location are validated and stored relationally."
    ),
)
def create_project(payload: ProjectCreate, context: CurrentAuth) -> ProjectResponse:
    return ProjectService(context.session).create(
        context.principal,
        payload,
        request_id=context.request_id,
        client_ip=context.client_ip,
        user_agent=context.user_agent,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get a project",
)
def get_project(project_id: uuid.UUID, context: CurrentAuth) -> ProjectResponse:
    return ProjectService(context.session).get(context.principal, project_id)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Update a project",
    description=(
        "Only draft and planning projects are editable. Status changes are checked "
        "against an explicit transition map and recorded in project status history."
    ),
)
def update_project(
    project_id: uuid.UUID, payload: ProjectUpdate, context: CurrentAuth
) -> ProjectResponse:
    return ProjectService(context.session).update(
        context.principal,
        project_id,
        payload,
        request_id=context.request_id,
        client_ip=context.client_ip,
        user_agent=context.user_agent,
    )


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a project",
    description="Administrator-only. The deletion and its audit event are committed together.",
)
def delete_project(project_id: uuid.UUID, context: CurrentAuth) -> Response:
    ProjectService(context.session).delete(
        context.principal,
        project_id,
        request_id=context.request_id,
        client_ip=context.client_ip,
        user_agent=context.user_agent,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
