"""Planning output, comparisons, convergence, roadmaps and reports."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import ConvergenceOutcome, RunStatus, db_enum

if TYPE_CHECKING:
    from app.models.catalogue import (
        Authority,
        ConvergenceRule,
        GuidelineClause,
        SchemeVersion,
    )
    from app.models.identity import User
    from app.models.projects import Project
    from app.models.rules import AssessmentRun


class PlanningRun(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "planning_runs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[RunStatus] = mapped_column(
        db_enum(RunStatus, "run_status"), nullable=False, server_default=text("'queued'")
    )
    objective_summary: Mapped[str | None] = mapped_column(Text)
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
    initiator: Mapped[User] = relationship(foreign_keys=[initiated_by])
    recommendations: Mapped[list[Recommendation]] = relationship(
        back_populates="planning_run", cascade="all, delete-orphan"
    )


class Recommendation(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "recommendations"
    __table_args__ = (UniqueConstraint("planning_run_id", "scheme_version_id"),)

    planning_run_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("planning_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id"), nullable=False
    )
    rank: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    relevance_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    score_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    excluded: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    exclusion_reason: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)

    planning_run: Mapped[PlanningRun] = relationship(back_populates="recommendations")
    scheme_version: Mapped[SchemeVersion] = relationship()
    citations: Mapped[list[RecommendationCitation]] = relationship(
        back_populates="recommendation", cascade="all, delete-orphan"
    )


class RecommendationCitation(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "recommendation_citations"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False,
    )
    clause_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id"), nullable=False
    )
    relevance: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))

    recommendation: Mapped[Recommendation] = relationship(back_populates="citations")
    clause: Mapped[GuidelineClause] = relationship()


class Comparison(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "comparisons"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    project: Mapped[Project] = relationship()
    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    items: Mapped[list[ComparisonItem]] = relationship(
        back_populates="comparison", cascade="all, delete-orphan"
    )


class ComparisonItem(Base):
    __tablename__ = "comparison_items"

    comparison_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("comparisons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    scheme_version_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id"), primary_key=True
    )

    comparison: Mapped[Comparison] = relationship(back_populates="items")
    scheme_version: Mapped[SchemeVersion] = relationship()


class ConvergenceAssessment(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "convergence_assessments"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    planning_run_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("planning_runs.id", ondelete="SET NULL")
    )
    scheme_version_a_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id"), nullable=False
    )
    scheme_version_b_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scheme_versions.id"), nullable=False
    )
    outcome: Mapped[ConvergenceOutcome] = mapped_column(
        db_enum(ConvergenceOutcome, "convergence_outcome"), nullable=False
    )
    convergence_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("convergence_rules.id")
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    project: Mapped[Project] = relationship()
    planning_run: Mapped[PlanningRun | None] = relationship()
    scheme_version_a: Mapped[SchemeVersion] = relationship(foreign_keys=[scheme_version_a_id])
    scheme_version_b: Mapped[SchemeVersion] = relationship(foreign_keys=[scheme_version_b_id])
    convergence_rule: Mapped[ConvergenceRule | None] = relationship()


class Roadmap(Base, UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin):
    __tablename__ = "roadmaps"
    __table_args__ = (UniqueConstraint("project_id", "version"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'draft'"))
    created_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    project: Mapped[Project] = relationship()
    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    stages: Mapped[list[RoadmapStage]] = relationship(
        back_populates="roadmap", cascade="all, delete-orphan"
    )


class RoadmapStage(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "roadmap_stages"
    __table_args__ = (UniqueConstraint("roadmap_id", "sequence"),)

    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("roadmaps.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    authority_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("authorities.id")
    )
    clause_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("guideline_clauses.id")
    )
    depends_on_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("roadmap_stages.id")
    )
    target_days: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'planned'"))

    roadmap: Mapped[Roadmap] = relationship(back_populates="stages")
    authority: Mapped[Authority | None] = relationship()
    clause: Mapped[GuidelineClause | None] = relationship()
    depends_on: Mapped[RoadmapStage | None] = relationship(remote_side="RoadmapStage.id")


class Report(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "reports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    report_type: Mapped[str] = mapped_column(Text, nullable=False)
    assessment_run_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("assessment_runs.id")
    )
    planning_run_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("planning_runs.id")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'draft'"))
    content_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    storage_path: Mapped[str | None] = mapped_column(Text)
    checksum_sha256: Mapped[str | None] = mapped_column(Text)
    generated_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    project: Mapped[Project] = relationship()
    assessment_run: Mapped[AssessmentRun | None] = relationship(back_populates="reports")
    planning_run: Mapped[PlanningRun | None] = relationship()
    generator: Mapped[User] = relationship(foreign_keys=[generated_by])
