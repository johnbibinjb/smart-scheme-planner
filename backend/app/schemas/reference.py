"""Read-only reference data for project and scheme forms."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict


class PanchayatRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    village_type: str | None = None


class BlockRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    panchayats: list[PanchayatRef] = []


class DistrictRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    state_code: str
    blocks: list[BlockRef] = []


class DepartmentRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    govt_level: str


class ReferenceData(BaseModel):
    districts: list[DistrictRef]
    departments: list[DepartmentRef]
