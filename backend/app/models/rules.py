"""Rule sets, deterministic assessment runs and their results."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    CheckStatus,
    EvidenceSufficiency,
    MissingItemType,
    RuleCategory,
    RunStatus,
    VerificationStatus,
    db_enum,
)

if TYPE_CHECKING:
    from app.models.catalogue import GuidelineClause, GuidelineDocument, SchemeVersion
    from app.models.identity import User
    from app.models.planning import Report
    from app.models.projects import Project, ProjectDocument


class RuleSet(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "rule_sets"

    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        db_enum(VerificationStatus, "verification_status"),
        nullable=False,
        server_default=text("'draft'"),
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scheme_version: Mapped[SchemeVersion] = relationship()
    rules: Mapped[list[Rule]] = relationship(back_populates="rule_set")
    assessment_runs: Mapped[list[AssessmentRun]] = relationship(back_populates="rule_set")


class Rule(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "rules"
    __table_args__ = (UniqueConstraint("rule_set_id", "rule_code"),)

    rule_set_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="CASCADE"), nullable=False
    )
    rule_code: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[RuleCategory] = mapped_column(
        db_enum(RuleCategory, "rule_category"), nullable=False
    )
    severity: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'blocking'"))
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_inputs: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    expression: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    expected_evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        db_enum(VerificationStatus, "verification_status"),
        nullable=False,
        server_default=text("'draft'"),
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    rule_set: Mapped[RuleSet] = relationship(back_populates="rules")
    clause: Mapped[GuidelineClause | None] = relationship()
    check_results: Mapped[list[CheckResult]] = relationship(back_populates="rule")


class AssessmentRun(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "assessment_runs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id"), nullable=False
    )
    rule_set_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("rule_sets.id"), nullable=False
    )
    guideline_document_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_documents.id"), nullable=False
    )
    status: Mapped[RunStatus] = mapped_column(
        db_enum(RunStatus, "run_status"), nullable=False, server_default=text("'queued'")
    )
    evidence_sufficiency: Mapped[EvidenceSufficiency | None] = mapped_column(
        db_enum(EvidenceSufficiency, "evidence_sufficiency")
    )
    model_provider: Mapped[str | None] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    retrieval_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    initiated_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship()
    scheme_version: Mapped[SchemeVersion] = relationship()
    rule_set: Mapped[RuleSet] = relationship(back_populates="assessment_runs")
    guideline_document: Mapped[GuidelineDocument] = relationship()
    initiator: Mapped[User] = relationship(foreign_keys=[initiated_by])
    results: Mapped[list[CheckResult]] = relationship(
        back_populates="assessment_run", cascade="all, delete-orphan"
    )
    missing_items: Mapped[list[AssessmentMissingItem]] = relationship(
        back_populates="assessment_run", cascade="all, delete-orphan"
    )
    reviews: Mapped[list[OfficerReview]] = relationship(
        back_populates="assessment_run", cascade="all, delete-orphan"
    )
    reports: Mapped[list[Report]] = relationship(back_populates="assessment_run")


class CheckResult(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "check_results"
    __table_args__ = (UniqueConstraint("assessment_run_id", "rule_id"),)

    assessment_run_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("assessment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("rules.id"), nullable=False
    )
    status: Mapped[CheckStatus] = mapped_column(
        db_enum(CheckStatus, "check_status"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    inputs_used: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )
    evidence_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("project_documents.id")
    )
    evidence_page_no: Mapped[int | None] = mapped_column(Integer)
    explanation: Mapped[str | None] = mapped_column(Text)
    explanation_model: Mapped[str | None] = mapped_column(Text)

    assessment_run: Mapped[AssessmentRun] = relationship(back_populates="results")
    rule: Mapped[Rule] = relationship(back_populates="check_results")
    clause: Mapped[GuidelineClause | None] = relationship()
    evidence_document: Mapped[ProjectDocument | None] = relationship()


class AssessmentMissingItem(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "assessment_missing_items"

    assessment_run_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("assessment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type: Mapped[MissingItemType] = mapped_column(
        db_enum(MissingItemType, "missing_item_type"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("rules.id")
    )
    required_document_code: Mapped[str | None] = mapped_column(Text)
    corrective_action: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("3"))

    assessment_run: Mapped[AssessmentRun] = relationship(back_populates="missing_items")
    rule: Mapped[Rule | None] = relationship()


class OfficerReview(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "officer_reviews"

    assessment_run_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("assessment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    disagrees_with_result: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    assessment_run: Mapped[AssessmentRun] = relationship(back_populates="reviews")
    reviewer: Mapped[User] = relationship(foreign_keys=[reviewer_id])
