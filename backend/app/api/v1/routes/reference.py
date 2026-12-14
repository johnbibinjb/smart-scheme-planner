"""Read-only form reference data."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.dependencies import CurrentAuth, require_capability
from app.schemas.reference import ReferenceData
from app.security.principal import Principal
from app.services.reference import ReferenceService

router = APIRouter(prefix="/reference", tags=["reference"])

ReferenceReader = Annotated[Principal, Depends(require_capability("projects:read"))]


@router.get(
    "",
    response_model=ReferenceData,
    summary="List districts, blocks, panchayats and departments",
    description=(
        "Active reference data used to populate project forms. Only authenticated "
        "officers may read it; it contains no personal data."
    ),
)
def get_reference(context: CurrentAuth, _: ReferenceReader) -> ReferenceData:
    return ReferenceService(context.session).get()
