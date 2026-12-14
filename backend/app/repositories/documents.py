"""Project document persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.projects import ProjectDocument


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, document_id: uuid.UUID, *, lock: bool = False) -> ProjectDocument | None:
        statement = (
            select(ProjectDocument)
            .where(ProjectDocument.id == document_id)
            .options(
                selectinload(ProjectDocument.project),
                selectinload(ProjectDocument.uploader),
            )
        )
        if lock:
            statement = statement.with_for_update()
        return self.session.scalars(statement).one_or_none()

    def checksum_exists(self, project_id: uuid.UUID, checksum: str) -> bool:
        return bool(
            self.session.scalar(
                select(ProjectDocument.id).where(
                    ProjectDocument.project_id == project_id,
                    ProjectDocument.checksum_sha256 == checksum,
                )
            )
        )

    def list_for_project(self, project_id: uuid.UUID) -> list[ProjectDocument]:
        statement = (
            select(ProjectDocument)
            .where(ProjectDocument.project_id == project_id)
            .order_by(ProjectDocument.created_at.asc(), ProjectDocument.id.asc())
        )
        return list(self.session.scalars(statement).all())

    def add(self, document: ProjectDocument) -> ProjectDocument:
        self.session.add(document)
        self.session.flush()
        return document

    def delete(self, document: ProjectDocument) -> None:
        self.session.delete(document)
        self.session.flush()
