"""Reference data service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.repositories.reference import ReferenceRepository
from app.schemas.reference import (
    BlockRef,
    DepartmentRef,
    DistrictRef,
    PanchayatRef,
    ReferenceData,
)


class ReferenceService:
    def __init__(self, session: Session) -> None:
        self.repository = ReferenceRepository(session)

    def get(self) -> ReferenceData:
        return ReferenceData(
            districts=[
                DistrictRef(
                    id=district.id,
                    code=district.code,
                    name=district.name,
                    state_code=district.state_code,
                    blocks=[
                        BlockRef(
                            id=block.id,
                            code=block.code,
                            name=block.name,
                            panchayats=[
                                PanchayatRef.model_validate(panchayat)
                                for panchayat in sorted(
                                    block.panchayats, key=lambda item: item.name
                                )
                            ],
                        )
                        for block in sorted(district.blocks, key=lambda item: item.name)
                    ],
                )
                for district in self.repository.districts()
            ],
            departments=[
                DepartmentRef(
                    id=department.id,
                    code=department.code,
                    name=department.name,
                    govt_level=department.govt_level.value,
                )
                for department in self.repository.departments()
            ],
        )
