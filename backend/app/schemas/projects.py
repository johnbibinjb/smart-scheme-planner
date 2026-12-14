"""Project CRUD contracts."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ProjectStatus


class LocationRef(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class DepartmentRef(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class ProjectLocationInput(BaseModel):
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    location_type: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=500)


class ProjectObjectiveInput(BaseModel):
    statement: str = Field(min_length=1, max_length=500)
    sequence: int = Field(default=1, ge=1, le=100)


class ProjectActivityInput(BaseModel):
    activity_code: str | None = Field(default=None, max_length=64)
    description: str = Field(min_length=1, max_length=1000)
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, max_length=32)
    estimated_cost: Decimal | None = Field(default=None, ge=0)


class ProjectBudgetInput(BaseModel):
    component: str = Field(min_length=1, max_length=120)
    amount: Decimal = Field(ge=0)
    funding_source_hint: str | None = Field(default=None, max_length=120)
    fiscal_year: str | None = Field(default=None, max_length=16)


class ProjectCreate(BaseModel):
    code: str | None = Field(default=None, min_length=3, max_length=80)
    title: str = Field(min_length=3, max_length=300)
    objective_text: str | None = Field(default=None, max_length=5000)
    department_id: uuid.UUID | None = None
    district_id: uuid.UUID
    block_id: uuid.UUID | None = None
    panchayat_id: uuid.UUID | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0)
    fiscal_year: str | None = Field(default=None, max_length=16)
    objectives: list[ProjectObjectiveInput] = Field(default_factory=list, max_length=50)
    activities: list[ProjectActivityInput] = Field(default_factory=list, max_length=200)
    budgets: list[ProjectBudgetInput] = Field(default_factory=list, max_length=100)
    location: ProjectLocationInput | None = None

    @field_validator("code")
    @classmethod
    def _clean_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/-_ ")
        if any(char not in allowed for char in cleaned):
            raise ValueError("code may contain letters, digits, '/', '-', '_' and spaces")
        return cleaned

    @model_validator(mode="after")
    def _budget_consistency(self) -> ProjectCreate:
        if self.estimated_cost is not None and self.budgets:
            total = sum((budget.amount for budget in self.budgets), Decimal(0))
            if total > self.estimated_cost:
                raise ValueError("Budget components cannot exceed the estimated project cost")
        return self


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=300)
    objective_text: str | None = Field(default=None, max_length=5000)
    department_id: uuid.UUID | None = None
    district_id: uuid.UUID | None = None
    block_id: uuid.UUID | None = None
    panchayat_id: uuid.UUID | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0)
    fiscal_year: str | None = Field(default=None, max_length=16)
    status: ProjectStatus | None = None
    objectives: list[ProjectObjectiveInput] | None = Field(default=None, max_length=50)
    activities: list[ProjectActivityInput] | None = Field(default=None, max_length=200)
    budgets: list[ProjectBudgetInput] | None = Field(default=None, max_length=100)
    location: ProjectLocationInput | None = None

    @model_validator(mode="after")
    def _budget_consistency(self) -> ProjectUpdate:
        if self.estimated_cost is not None and self.budgets:
            total = sum((budget.amount for budget in self.budgets), Decimal(0))
            if total > self.estimated_cost:
                raise ValueError("Budget components cannot exceed the estimated project cost")
        return self


class ProjectObjectiveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    statement: str
    sequence: int


class ProjectActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_code: str | None
    description: str
    quantity: Decimal | None
    unit: str | None
    estimated_cost: Decimal | None


class ProjectBudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    component: str
    amount: Decimal
    funding_source_hint: str | None
    fiscal_year: str | None


class ProjectLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    latitude: Decimal | None
    longitude: Decimal | None
    location_type: str | None
    address: str | None


class ProjectStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: ProjectStatus | None
    to_status: ProjectStatus
    changed_at: datetime
    note: str | None


class ProjectResponse(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    objective_text: str | None
    status: ProjectStatus
    estimated_cost: Decimal | None
    fiscal_year: str | None
    district: LocationRef
    block: LocationRef | None
    panchayat: LocationRef | None
    department: DepartmentRef | None
    created_by: uuid.UUID
    created_by_name: str
    created_at: datetime
    updated_at: datetime
    objectives: list[ProjectObjectiveResponse]
    activities: list[ProjectActivityResponse]
    budgets: list[ProjectBudgetResponse]
    location: ProjectLocationResponse | None
    status_history: list[ProjectStatusHistoryResponse]
    documents_count: int = 0
