"""Authentication request and response contracts."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RoleGrantResponse(BaseModel):
    role_code: str
    role_name: str
    scope_type: str
    scope_label: str
    district_id: uuid.UUID | None = None
    block_id: uuid.UUID | None = None
    panchayat_id: uuid.UUID | None = None


class MeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Output only: stored identity values are returned without re-validation,
    # so legacy data cannot turn a profile read into a 500.
    email: str
    full_name: str
    is_active: bool
    roles: list[RoleGrantResponse]
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    designation: str | None = None
    employee_code: str | None = None
    last_sign_in_at: datetime | None = None


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int
    user: MeResponse


class LogoutResponse(BaseModel):
    message: str = "Session ended"
