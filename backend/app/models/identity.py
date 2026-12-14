"""Departments, geography, users, roles and officer profiles."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Text, func, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import GovtLevel, RoleCode, ScopeType, db_enum


class Department(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "departments"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    govt_level: Mapped[GovtLevel] = mapped_column(db_enum(GovtLevel, "govt_level"), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("departments.id")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    parent: Mapped[Department | None] = relationship(
        back_populates="children", remote_side="Department.id"
    )
    children: Mapped[list[Department]] = relationship(back_populates="parent")


class District(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "districts"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    state_code: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'TN'"))

    blocks: Mapped[list[Block]] = relationship(back_populates="district")


class Block(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "blocks"

    district_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("districts.id"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)

    district: Mapped[District] = relationship(back_populates="blocks")
    panchayats: Mapped[list[Panchayat]] = relationship(back_populates="block")


class Panchayat(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "panchayats"

    block_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("blocks.id"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    village_type: Mapped[str | None] = mapped_column(Text)

    block: Mapped[Block] = relationship(back_populates="panchayats")


class User(Base, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "users"

    # Mirrors auth.users.id; no credential material is stored here.
    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    auth_provider: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'supabase'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    profile_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    role_assignments: Mapped[list[UserRole]] = relationship(
        back_populates="user", foreign_keys="UserRole.user_id"
    )
    profile: Mapped[OfficerProfile | None] = relationship(back_populates="user")


class Role(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "roles"

    code: Mapped[RoleCode] = mapped_column(db_enum(RoleCode, "role_code"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    assignments: Mapped[list[UserRole]] = relationship(back_populates="role")


class UserRole(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "user_roles"
    # The database's partial-expression unique index includes the three scope
    # columns; it is intentionally not replicated as a plain ORM constraint.

    user_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("roles.id"), nullable=False
    )
    scope_type: Mapped[ScopeType] = mapped_column(
        db_enum(ScopeType, "scope_type"), nullable=False, server_default=text("'global'")
    )
    district_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("districts.id")
    )
    block_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("blocks.id"))
    panchayat_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("panchayats.id")
    )
    granted_by: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped[User] = relationship(back_populates="role_assignments", foreign_keys=[user_id])
    role: Mapped[Role] = relationship(back_populates="assignments")
    district: Mapped[District | None] = relationship()
    block: Mapped[Block | None] = relationship()
    panchayat: Mapped[Panchayat | None] = relationship()


class OfficerProfile(Base, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "officer_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    designation: Mapped[str] = mapped_column(Text, nullable=False)
    employee_code: Mapped[str | None] = mapped_column(Text, unique=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("departments.id")
    )

    user: Mapped[User] = relationship(back_populates="profile")
    department: Mapped[Department | None] = relationship()
