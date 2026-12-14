"""Scheme catalogue, guideline sources, criteria, funding and restrictions."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    ARRAY,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    ConvergenceOutcome,
    GovtLevel,
    SchemeLevel,
    VerificationStatus,
    db_enum,
)

if TYPE_CHECKING:
    from app.models.identity import Department
    from app.models.rules import Rule


class SourceRecord(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "source_records"

    title: Mapped[str] = mapped_column(Text, nullable=False)
    publisher: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    official_reference_no: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(Text)
    retrieved_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    scheme_versions: Mapped[list[SchemeVersion]] = relationship(back_populates="source_record")
    guideline_documents: Mapped[list[GuidelineDocument]] = relationship(
        back_populates="source_record"
    )


class Scheme(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "schemes"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    scheme_level: Mapped[SchemeLevel] = mapped_column(
        db_enum(SchemeLevel, "scheme_level"), nullable=False
    )
    sponsoring_department_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("departments.id")
    )
    theme: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    sponsoring_department: Mapped[Department | None] = relationship()
    versions: Mapped[list[SchemeVersion]] = relationship(back_populates="scheme")
    category_links: Mapped[list[SchemeCategoryLink]] = relationship(back_populates="scheme")


class SchemeVersion(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "scheme_versions"
    __table_args__ = (UniqueConstraint("scheme_id", "version_no"),)

    scheme_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("schemes.id", ondelete="RESTRICT"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        db_enum(VerificationStatus, "verification_status"),
        nullable=False,
        server_default=text("'draft'"),
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("source_records.id")
    )
    supersedes_version_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id")
    )
    change_summary: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scheme: Mapped[Scheme] = relationship(back_populates="versions")
    source_record: Mapped[SourceRecord | None] = relationship(back_populates="scheme_versions")
    guideline_documents: Mapped[list[GuidelineDocument]] = relationship(
        back_populates="scheme_version"
    )
    eligibility_criteria: Mapped[list[EligibilityCriterion]] = relationship(
        back_populates="scheme_version"
    )
    permitted_activities: Mapped[list[PermittedActivity]] = relationship(
        back_populates="scheme_version"
    )
    restrictions: Mapped[list[Restriction]] = relationship(back_populates="scheme_version")
    funding_conditions: Mapped[list[FundingCondition]] = relationship(
        back_populates="scheme_version"
    )
    required_documents: Mapped[list[RequiredDocument]] = relationship(
        back_populates="scheme_version"
    )
    authority_links: Mapped[list[SchemeAuthority]] = relationship(back_populates="scheme_version")
    timeline_stages: Mapped[list[SchemeTimelineStage]] = relationship(
        back_populates="scheme_version"
    )


class GuidelineDocument(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "guideline_documents"

    scheme_version_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id")
    )
    source_record_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("source_records.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    doc_type: Mapped[str] = mapped_column(Text, nullable=False)
    version_label: Mapped[str | None] = mapped_column(Text)
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        db_enum(VerificationStatus, "verification_status"),
        nullable=False,
        server_default=text("'draft'"),
    )
    supersedes_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_documents.id")
    )
    storage_path: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int | None] = mapped_column(Integer)
    language: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scheme_version: Mapped[SchemeVersion | None] = relationship(
        back_populates="guideline_documents"
    )
    source_record: Mapped[SourceRecord] = relationship(back_populates="guideline_documents")
    clauses: Mapped[list[GuidelineClause]] = relationship(back_populates="guideline_document")


class GuidelineClause(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "guideline_clauses"

    guideline_document_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("guideline_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    clause_no: Mapped[str | None] = mapped_column(Text)
    parent_clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )
    heading: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_from: Mapped[int] = mapped_column(Integer, nullable=False)
    page_to: Mapped[int] = mapped_column(Integer, nullable=False)

    guideline_document: Mapped[GuidelineDocument] = relationship(back_populates="clauses")
    chunks: Mapped[list[DocumentChunk]] = relationship(back_populates="guideline_clause")


class DocumentChunk(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "document_chunks"
    __table_args__ = (UniqueConstraint("guideline_clause_id", "chunk_index"),)

    guideline_clause_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("guideline_clauses.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer)
    embedding_model: Mapped[str | None] = mapped_column(Text)
    embedding_dim: Mapped[int | None] = mapped_column(Integer)
    vector_id: Mapped[str | None] = mapped_column(Text, unique=True)
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    guideline_clause: Mapped[GuidelineClause] = relationship(back_populates="chunks")


class SchemeCategory(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "scheme_categories"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)


class SchemeCategoryLink(Base):
    __tablename__ = "scheme_category_links"

    scheme_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("schemes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("scheme_categories.id", ondelete="CASCADE"),
        primary_key=True,
    )

    scheme: Mapped[Scheme] = relationship(back_populates="category_links")
    category: Mapped[SchemeCategory] = relationship()


class EligibilityCriterion(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "eligibility_criteria"
    __table_args__ = (UniqueConstraint("scheme_version_id", "criterion_code"),)

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    criterion_code: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    applies_to: Mapped[str] = mapped_column(Text, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("rules.id", ondelete="SET NULL")
    )
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="eligibility_criteria")
    clause: Mapped[GuidelineClause | None] = relationship()
    rule: Mapped[Rule | None] = relationship()


class PermittedActivity(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "permitted_activities"
    __table_args__ = (UniqueConstraint("scheme_version_id", "activity_code"),)

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    activity_code: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    max_funding_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="permitted_activities")
    clause: Mapped[GuidelineClause | None] = relationship()


class Restriction(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "restrictions"
    __table_args__ = (UniqueConstraint("scheme_version_id", "restriction_code"),)

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    restriction_code: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'blocking'"))
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="restrictions")
    clause: Mapped[GuidelineClause | None] = relationship()


class FundingCondition(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "funding_conditions"

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    component: Mapped[str] = mapped_column(Text, nullable=False)
    funding_pattern: Mapped[str] = mapped_column(Text, nullable=False)
    central_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    state_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    beneficiary_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    max_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    unit_basis: Mapped[str | None] = mapped_column(Text)
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="funding_conditions")
    clause: Mapped[GuidelineClause | None] = relationship()


class Authority(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "authorities"

    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    govt_level: Mapped[GovtLevel] = mapped_column(db_enum(GovtLevel, "govt_level"), nullable=False)
    contact_ref: Mapped[str | None] = mapped_column(Text)


class SchemeAuthority(Base):
    __tablename__ = "scheme_authorities"

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("scheme_versions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    authority_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("authorities.id"), primary_key=True
    )
    authority_role: Mapped[str] = mapped_column(Text, primary_key=True)

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="authority_links")
    authority: Mapped[Authority] = relationship()


class RequiredDocument(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "required_documents"
    __table_args__ = (UniqueConstraint("scheme_version_id", "document_code"),)

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    document_code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    accepted_formats: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("ARRAY['application/pdf']::text[]")
    )
    issuer_authority_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("authorities.id")
    )
    is_mandatory: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'application'"))
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="required_documents")
    issuer_authority: Mapped[Authority | None] = relationship()
    clause: Mapped[GuidelineClause | None] = relationship()


class ConvergenceRule(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "convergence_rules"
    __table_args__ = (UniqueConstraint("scheme_version_a_id", "scheme_version_b_id"),)

    scheme_version_a_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    scheme_version_b_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    outcome: Mapped[ConvergenceOutcome] = mapped_column(
        db_enum(ConvergenceOutcome, "convergence_outcome"), nullable=False
    )
    conditions_text: Mapped[str | None] = mapped_column(Text)
    max_combined_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    clause_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id"), nullable=False
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        db_enum(VerificationStatus, "verification_status"),
        nullable=False,
        server_default=text("'draft'"),
    )

    scheme_version_a: Mapped[SchemeVersion] = relationship(foreign_keys=[scheme_version_a_id])
    scheme_version_b: Mapped[SchemeVersion] = relationship(foreign_keys=[scheme_version_b_id])
    clause: Mapped[GuidelineClause] = relationship()


class SchemeTimelineStage(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "scheme_timeline_stages"
    __table_args__ = (UniqueConstraint("scheme_version_id", "stage", "sequence"),)

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    sequence: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    typical_days: Mapped[int | None] = mapped_column(Integer)
    authority_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("authorities.id")
    )
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )

    scheme_version: Mapped[SchemeVersion] = relationship(back_populates="timeline_stages")
    authority: Mapped[Authority | None] = relationship()
    clause: Mapped[GuidelineClause | None] = relationship()
