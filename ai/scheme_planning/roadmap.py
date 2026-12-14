"""Draft roadmap assembly from verified catalogue stages.

A roadmap is a draft planning aid. It carries gaps rather than inventing a
stage, authority, duration or approval that the catalogue does not record.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StageView:
    stage: str
    sequence: int
    title: str
    typical_days: int | None = None
    authority_id: str | None = None
    authority_name: str | None = None
    clause_id: str | None = None


@dataclass(frozen=True)
class DocumentRequirementView:
    document_code: str
    name: str
    is_mandatory: bool
    stage: str = "application"
    authority_id: str | None = None
    issuer_authority: str | None = None
    clause_id: str | None = None


@dataclass(frozen=True)
class SchemeRoadmapInput:
    scheme_version_id: str
    scheme_code: str
    scheme_name: str
    stages: tuple[StageView, ...] = ()
    documents: tuple[DocumentRequirementView, ...] = ()


@dataclass(frozen=True)
class RoadmapStageDraft:
    sequence: int
    stage: str
    title: str
    description: str
    authority_id: str | None = None
    authority_name: str | None = None
    clause_id: str | None = None
    target_days: int | None = None
    status: str = "planned"

    def as_dict(self) -> dict[str, object]:
        return {
            "sequence": self.sequence,
            "stage": self.stage,
            "title": self.title,
            "description": self.description,
            "authority_id": self.authority_id,
            "authority_name": self.authority_name,
            "clause_id": self.clause_id,
            "target_days": self.target_days,
            "status": self.status,
        }


@dataclass(frozen=True)
class RoadmapDraft:
    stages: tuple[RoadmapStageDraft, ...] = ()
    limitations: tuple[str, ...] = field(default_factory=tuple)
    blocked: bool = False


@dataclass(frozen=True)
class _Row:
    sequence: int
    stage: str
    title: str
    description: str
    authority_id: str | None = None
    authority_name: str | None = None
    clause_id: str | None = None
    target_days: int | None = None
    status: str = "planned"


def build_roadmap(
    selections: list[SchemeRoadmapInput],
    *,
    prohibited_pairs: list[tuple[str, str]] | None = None,
) -> RoadmapDraft:
    limitations: list[str] = []
    blocked = bool(prohibited_pairs)
    rows: list[_Row] = []
    seen: set[tuple[str, str]] = set()

    for selection in selections:
        if not selection.stages:
            limitations.append(
                f"No verified timeline stages are recorded for {selection.scheme_code}."
            )
        for stage in sorted(selection.stages, key=lambda item: (item.stage, item.sequence)):
            key = (stage.stage.strip().lower(), stage.title.strip().lower())
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                _Row(
                    sequence=stage.sequence,
                    stage=stage.stage,
                    title=stage.title,
                    description=(
                        f"Recorded for {selection.scheme_code} — "
                        f"{selection.scheme_name}."
                    ),
                    authority_id=stage.authority_id,
                    authority_name=stage.authority_name,
                    clause_id=stage.clause_id,
                    target_days=stage.typical_days,
                )
            )

        for document in selection.documents:
            key = ("document", document.name.strip().lower())
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                _Row(
                    sequence=max((row.sequence for row in rows), default=0) + 1,
                    stage=document.stage,
                    title=f"Prepare and obtain {document.name}",
                    description=(
                        f"Required document {document.document_code} for "
                        f"{selection.scheme_code}."
                        + (" Mandatory." if document.is_mandatory else " Advisory.")
                    ),
                    authority_id=document.authority_id,
                    authority_name=document.issuer_authority,
                    clause_id=document.clause_id,
                )
            )

    if not selections:
        limitations.append("No scheme was selected, so no roadmap was generated.")

    rows.sort(key=lambda row: (row.sequence, row.stage, row.title))
    if blocked and prohibited_pairs:
        rows.insert(
            0,
            _Row(
                sequence=1,
                stage="approval",
                title="Resolve prohibited convergence before proceeding",
                description=(
                    "A verified rule prohibits combining "
                    + "; ".join(f"{left} with {right}" for left, right in prohibited_pairs)
                    + ". The draft roadmap is blocked until the officer selects a "
                    "different combination."
                ),
                status="blocked",
            ),
        )

    stages = tuple(
        RoadmapStageDraft(
            sequence=index,
            stage=row.stage,
            title=row.title,
            description=row.description,
            authority_id=row.authority_id,
            authority_name=row.authority_name,
            clause_id=row.clause_id,
            target_days=row.target_days,
            status=row.status,
        )
        for index, row in enumerate(rows, start=1)
    )

    if not stages and selections:
        limitations.append(
            "No roadmap stages could be assembled from the recorded catalogue data."
        )

    return RoadmapDraft(
        stages=stages,
        limitations=tuple(limitations),
        blocked=blocked,
    )


__all__ = [
    "DocumentRequirementView",
    "RoadmapDraft",
    "RoadmapStageDraft",
    "SchemeRoadmapInput",
    "StageView",
    "build_roadmap",
]
