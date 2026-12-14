"""Reference data queries (geography and departments)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.identity import Block, Department, District


class ReferenceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def districts(self) -> list[District]:
        statement = (
            select(District)
            .options(selectinload(District.blocks).selectinload(Block.panchayats))
            .order_by(District.name)
        )
        return list(self.session.scalars(statement).unique().all())

    def departments(self) -> list[Department]:
        statement = (
            select(Department)
            .where(Department.is_active.is_(True))
            .order_by(Department.name)
        )
        return list(self.session.scalars(statement).all())
