"""Verified scheme catalogue routes."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentAuth
from app.schemas.common import Page
from app.schemas.schemes import CategoryResponse, SchemeDetail, SchemeListItem
from app.services.schemes import SchemeService

router = APIRouter(prefix="/schemes", tags=["schemes"])


@router.get(
    "",
    response_model=Page[SchemeListItem],
    summary="List current verified scheme versions",
    description=(
        "Only verified versions effective on the requested date are returned. "
        "Superseded and unverified versions are excluded by policy."
    ),
)
def list_schemes(
    context: CurrentAuth,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=120)] = None,
    level: Annotated[str | None, Query(pattern="^(central|state|district_fund|special_purpose_fund)$")] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    theme: Annotated[str | None, Query(max_length=120)] = None,
    department_id: uuid.UUID | None = None,
    effective_on: date | None = None,
) -> Page[SchemeListItem]:
    return SchemeService(context.session).list(
        context.principal,
        page=page,
        page_size=page_size,
        search=search,
        level=level,
        category=category,
        theme=theme,
        department_id=department_id,
        effective_on=effective_on,
    )


@router.get(
    "/categories",
    response_model=list[CategoryResponse],
    summary="List scheme categories",
)
def list_categories(context: CurrentAuth) -> list[CategoryResponse]:
    return SchemeService(context.session).categories(context.principal)


@router.get(
    "/{scheme_id}",
    response_model=SchemeDetail,
    summary="Get a scheme with criteria, funding, restrictions and timeline",
    description=(
        "Returns human-readable catalogue data for the current verified version. "
        "A missing verified version produces 404 rather than falling back to draft data."
    ),
)
def get_scheme(
    scheme_id: uuid.UUID,
    context: CurrentAuth,
    effective_on: date | None = None,
) -> SchemeDetail:
    return SchemeService(context.session).get(
        context.principal, scheme_id, effective_on=effective_on
    )
