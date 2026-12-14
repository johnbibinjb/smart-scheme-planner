"""Verified-caller principal, loaded from public.users and user_roles."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

from app.security.permissions import CAPABILITIES, WRITE_ROLES

if TYPE_CHECKING:
    from app.models.identity import User


@dataclass(frozen=True)
class RoleGrant:
    role_code: str
    role_name: str
    scope_type: str
    district_id: uuid.UUID | None = None
    block_id: uuid.UUID | None = None
    panchayat_id: uuid.UUID | None = None
    district_name: str | None = None
    block_name: str | None = None
    panchayat_name: str | None = None

    @property
    def scope_label(self) -> str:
        if self.scope_type == "global":
            return "Statewide"
        if self.scope_type == "district":
            return self.district_name or "District"
        if self.scope_type == "block":
            return self.block_name or "Block"
        if self.scope_type == "panchayat":
            return self.panchayat_name or "Panchayat"
        return self.scope_type


@dataclass(frozen=True)
class Principal:
    user_id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    grants: tuple[RoleGrant, ...] = field(default_factory=tuple)
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    designation: str | None = None
    employee_code: str | None = None
    last_sign_in_at: datetime | None = None
    token_expires_at: int | None = None

    @property
    def role_codes(self) -> tuple[str, ...]:
        return tuple(sorted({grant.role_code for grant in self.grants}))

    @property
    def is_admin(self) -> bool:
        return "admin" in self.role_codes

    @property
    def can_write(self) -> bool:
        return bool(set(self.role_codes) & WRITE_ROLES)

    def has_role(self, role_code: str) -> bool:
        return role_code in self.role_codes

    def has_capability(self, capability: str) -> bool:
        return any(
            capability in CAPABILITIES.get(role, frozenset()) for role in self.role_codes
        )

    def can_access_scope(
        self,
        district_id: uuid.UUID | None,
        block_id: uuid.UUID | None = None,
        panchayat_id: uuid.UUID | None = None,
    ) -> bool:
        """Whether any grant covers the resource's geographic location."""

        if self.is_admin:
            return True
        for grant in self.grants:
            if grant.scope_type == "global":
                return True
            if (
                grant.scope_type == "district"
                and district_id is not None
                and grant.district_id == district_id
            ):
                return True
            if (
                grant.scope_type == "block"
                and block_id is not None
                and grant.block_id == block_id
            ):
                return True
            if (
                grant.scope_type == "panchayat"
                and panchayat_id is not None
                and grant.panchayat_id == panchayat_id
            ):
                return True
        return False

    @classmethod
    def from_user(cls, user: User, token_expires_at: int | None = None) -> Principal:
        grants: list[RoleGrant] = []
        for assignment in user.role_assignments:
            role = assignment.role
            if role is None:
                continue
            grants.append(
                RoleGrant(
                    role_code=role.code.value if hasattr(role.code, "value") else str(role.code),
                    role_name=role.name,
                    scope_type=(
                        assignment.scope_type.value
                        if hasattr(assignment.scope_type, "value")
                        else str(assignment.scope_type)
                    ),
                    district_id=assignment.district_id,
                    block_id=assignment.block_id,
                    panchayat_id=assignment.panchayat_id,
                    district_name=assignment.district.name if assignment.district else None,
                    block_name=assignment.block.name if assignment.block else None,
                    panchayat_name=assignment.panchayat.name if assignment.panchayat else None,
                )
            )
        profile = user.profile
        return cls(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_active=user.is_active,
            grants=tuple(grants),
            department_id=profile.department_id if profile else None,
            department_name=profile.department.name if profile and profile.department else None,
            designation=profile.designation if profile else None,
            employee_code=profile.employee_code if profile else None,
            last_sign_in_at=user.last_sign_in_at,
            token_expires_at=token_expires_at,
        )
