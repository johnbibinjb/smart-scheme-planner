"""Projects, their structure, uploaded documents and extracted facts."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    ExtractionMethod,
    FactStatus,
    ProjectStatus,
    UploadStatus,
    db_enum,
)

if TYPE_CHECKING:
    from app.models.identity import Block, Department, District, Panchayat, User


class Project(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "projects"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    objective_text: Mapped[str | None] = mapped_column(Text)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("departments.id")
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("districts.id"), nullable=False, index=True
    )
    block_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("blocks.id"))
    panchayat_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("panchayats.id")
    )
    status: Mapped[ProjectStatus] = mapped_column(
        db_enum(ProjectStatus, "project_status"),
        nullable=False,
        server_default=text("'draft'"),
    )
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    fiscal_year: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )

    department: Mapped[Department | None] = relationship()
    district: Mapped[District] = relationship()
    block: Mapped[Block | None] = relationship()
    panchayat: Mapped[Panchayat | None] = relationship()
    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    locations: Mapped[list[ProjectLocation]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    objectives: Mapped[list[ProjectObjective]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    budgets: Mapped[list[ProjectBudget]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    activities: Mapped[list[ProjectActivity]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    status_history: Mapped[list[ProjectStatusHistory]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    documents: Mapped[list[ProjectDocument]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    facts: Mapped[list[ExtractedFact]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )


class ProjectLocation(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "project_locations"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    location_type: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="locations")


class ProjectObjective(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "project_objectives"
    __table_args__ = (UniqueConstraint("project_id", "sequence"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    sequence: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("1"))

    project: Mapped[Project] = relationship(back_populates="objectives")


class ProjectBudget(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "project_budgets"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    funding_source_hint: Mapped[str | None] = mapped_column(Text)
    fiscal_year: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="budgets")


class ProjectActivity(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "project_activities"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_code: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit: Mapped[str | None] = mapped_column(Text)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))

    project: Mapped[Project] = relationship(back_populates="activities")


class ProjectStatusHistory(Base):
    __tablename__ = "project_status_history"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[ProjectStatus | None] = mapped_column(
        db_enum(ProjectStatus, "project_status")
    )
    to_status: Mapped[ProjectStatus] = mapped_column(
        db_enum(ProjectStatus, "project_status"), nullable=False
    )
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    note: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="status_history")
    changed_by_user: Mapped[User | None] = relationship(foreign_keys=[changed_by])


class ProjectDocument(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "project_documents"
    __table_args__ = (UniqueConstraint("project_id", "checksum_sha256"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)
    detected_mime_type: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)
    upload_status: Mapped[UploadStatus] = mapped_column(
        db_enum(UploadStatus, "upload_status"),
        nullable=False,
        server_default=text("'uploaded'"),
    )
    ocr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="documents")
    uploader: Mapped[User] = relationship(foreign_keys=[uploaded_by])
    pages: Mapped[list[DocumentPage]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )
    facts: Mapped[list[ExtractedFact]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )


class DocumentPage(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "document_pages"
    __table_args__ = (UniqueConstraint("project_document_id", "page_no"),)

    project_document_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("project_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str | None] = mapped_column(Text)
    extraction_method: Mapped[ExtractionMethod] = mapped_column(
        db_enum(ExtractionMethod, "extraction_method"), nullable=False
    )
    ocr_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    width_px: Mapped[int | None] = mapped_column(Integer)
    height_px: Mapped[int | None] = mapped_column(Integer)

    document: Mapped[ProjectDocument] = relationship(back_populates="pages")


class ExtractedFact(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "extracted_facts"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    project_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("project_documents.id", ondelete="CASCADE")
    )
    document_page_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_pages.id", ondelete="SET NULL")
    )
    field_key: Mapped[str] = mapped_column(Text, nullable=False)
    value_text: Mapped[str | None] = mapped_column(Text)
    value_num: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    value_bool: Mapped[bool | None] = mapped_column(Boolean)
    value_date: Mapped[date | None] = mapped_column(Date)
    value_json: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    extraction_model: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    status: Mapped[FactStatus] = mapped_column(
        db_enum(FactStatus, "fact_status"), nullable=False, server_default=text("'extracted'")
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_note: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="facts")
    document: Mapped[ProjectDocument | None] = relationship(back_populates="facts")
    page: Mapped[DocumentPage | None] = relationship()
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])
