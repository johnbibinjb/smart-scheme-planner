"""User and authorization lookups."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.identity import OfficerProfile, User, UserRole


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_for_auth(self, user_id: uuid.UUID) -> User | None:
        statement = (
            select(User)
            .where(User.id == user_id)
            .options(
                selectinload(User.role_assignments).selectinload(UserRole.role),
                selectinload(User.role_assignments).selectinload(UserRole.district),
                selectinload(User.role_assignments).selectinload(UserRole.block),
                selectinload(User.role_assignments).selectinload(UserRole.panchayat),
                selectinload(User.profile).selectinload(OfficerProfile.department),
            )
        )
        return self.session.scalars(statement).one_or_none()
