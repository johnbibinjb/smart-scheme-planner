"""Shared read helpers for the Phase 4 engines.

Everything here is deterministic. AI output is never allowed to supply a value
that this module could otherwise read from the project record or a reviewed fact.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from ai.retrieval.service import Citation
from ai.scheme_planning.scoring import ProjectProfile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFound, PermissionDenied
from app.models.catalogue import GuidelineClause, GuidelineDocument
from app.models.enums import FactStatus, UploadStatus
from app.models.projects import ExtractedFact, Project, ProjectDocument
from app.models.rules import Rule, RuleSet
from app.repositories.projects import ProjectRepository
from app.schemas.planning import CitationResponse
from app.security.principal import Principal

UNUSABLE_UPLOAD_STATUSES = {UploadStatus.FAILED, UploadStatus.QUARANTINED}
CONFIDENT_FACT_THRESHOLD = Decimal("0.8500")


def load_project(
    session: Session, principal: Principal, project_id: uuid.UUID
) -> Project:
    project = ProjectRepository(session).get(project_id)
    if project is None or not principal.can_access_scope(
        project.district_id, project.block_id, project.panchayat_id
    ):
        raise NotFound("Project not found")
    return project


def require_project_write(principal: Principal) -> None:
    if not principal.has_capability("projects:write"):
        raise PermissionDenied("Your role cannot modify this project")


def assessment_day(value: date | None) -> date:
    return value or date.today()


def build_profile(project: Project, on_date: date) -> ProjectProfile:
    department = project.department.name if project.department else None
    activities = tuple(
        item.description for item in project.activities if item.description
    )
    objectives = tuple(item.statement for item in project.objectives if item.statement)
    return ProjectProfile(
        project_id=str(project.id),
        title=project.title,
        objective_text=project.objective_text,
        district=project.district.name if project.district else "",
        block=project.block.name if project.block else None,
        panchayat=project.panchayat.name if project.panchayat else None,
        department=department,
        estimated_cost=project.estimated_cost,
        activities=activities,
        objectives=objectives,
        fiscal_year=project.fiscal_year,
        assessment_date=on_date,
    )


def project_documents(session: Session, project_id: uuid.UUID) -> list[ProjectDocument]:
    statement = (
        select(ProjectDocument)
        .where(ProjectDocument.project_id == project_id)
        .order_by(ProjectDocument.created_at.asc(), ProjectDocument.id.asc())
    )
    return list(session.scalars(statement).all())


def present_evidence_codes(documents: list[ProjectDocument]) -> set[str]:
    return {
        document.document_type.strip().lower()
        for document in documents
        if document.upload_status not in UNUSABLE_UPLOAD_STATUSES
    }


def evidence_document_for(
    documents: list[ProjectDocument], code: str
) -> ProjectDocument | None:
    normalised = code.strip().lower()
    for document in documents:
        if (
            document.document_type.strip().lower() == normalised
            and document.upload_status not in UNUSABLE_UPLOAD_STATUSES
        ):
            return document
    return None


def project_facts(session: Session, project_id: uuid.UUID) -> list[ExtractedFact]:
    statement = (
        select(ExtractedFact)
        .where(ExtractedFact.project_id == project_id)
        .order_by(ExtractedFact.created_at.asc(), ExtractedFact.id.asc())
        .options(selectinload(ExtractedFact.page))
    )
    return list(session.scalars(statement).all())


def usable_facts(facts: list[ExtractedFact]) -> list[ExtractedFact]:
    result: list[ExtractedFact] = []
    for fact in facts:
        if fact.status in {FactStatus.CONFIRMED, FactStatus.CORRECTED} or (
            fact.status == FactStatus.EXTRACTED
            and fact.confidence >= CONFIDENT_FACT_THRESHOLD
        ):
            result.append(fact)
    return result


def build_rule_inputs(
    project: Project,
    facts: list[ExtractedFact],
) -> dict[str, Any]:
    """Assemble the nested value map consumed by the static rule evaluator."""

    budget_total = sum(
        (budget.amount for budget in project.budgets), Decimal(0)
    ) if project.budgets else None
    project_values: dict[str, Any] = {
        "id": str(project.id),
        "code": project.code,
        "title": project.title,
        "status": project.status.value,
        "district": project.district.name if project.district else None,
        "block": project.block.name if project.block else None,
        "panchayat": project.panchayat.name if project.panchayat else None,
        "department": project.department.name if project.department else None,
        "activities": [item.description for item in project.activities],
        "activity_codes": [
            item.activity_code for item in project.activities if item.activity_code
        ],
        "objectives": [item.statement for item in project.objectives],
        "budget_total": budget_total,
        "budget_components": {
            budget.component: budget.amount for budget in project.budgets
        },
    }
    if project.objective_text:
        project_values["objective_text"] = project.objective_text
    if project.estimated_cost is not None:
        project_values["estimated_cost"] = project.estimated_cost
    if project.fiscal_year:
        project_values["fiscal_year"] = project.fiscal_year

    fact_values = _nested_fact_values(facts)

    # A reviewed cost fact can supply the project cost only when the project
    # record does not already have a value. Officer-entered data wins.
    if (
        "estimated_cost" not in project_values
        and isinstance(fact_values.get("cost"), Decimal)
    ):
        project_values["estimated_cost"] = fact_values["cost"]

    return {
        "project": project_values,
        "fact": fact_values,
        "facts": fact_values,
    }


def _nested_fact_values(facts: list[ExtractedFact]) -> dict[str, Any]:
    """Build the ``fact.*`` namespace consumed by rule expressions.

    Stored fact keys are dotted and validated by the database, for example
    ``fact.cost``. The evaluator resolves a dotted path through nested mappings,
    so the namespace has to be rebuilt here rather than flattened.
    """

    values: dict[str, Any] = {}
    for fact in usable_facts(facts):
        value = _fact_value(fact)
        if value is None:
            continue
        parts = fact.field_key.split(".", 1)
        if len(parts) != 2 or parts[0] != "fact":
            # Facts outside the fact namespace are retained for traceability but
            # cannot silently override project or compliance inputs.
            continue
        key = parts[1]
        if key in {"objective", "activity", "supporting_document"}:
            bucket = values.setdefault(key, [])
            if isinstance(bucket, list) and value not in bucket:
                bucket.append(value)
        else:
            values[key] = value
    return values


def unconfirmed_fact_keys(facts: list[ExtractedFact]) -> list[str]:
    return [
        fact.field_key
        for fact in usable_facts(facts)
        if fact.status == FactStatus.EXTRACTED
    ]


def _fact_value(fact: ExtractedFact) -> Any:
    if fact.value_num is not None:
        return fact.value_num
    if fact.value_bool is not None:
        return fact.value_bool
    if fact.value_date is not None:
        return fact.value_date
    if fact.value_text is not None:
        return fact.value_text
    if fact.value_json is not None:
        return fact.value_json
    return None


def resolve_rule_set(
    *,
    rule_sets: list[RuleSet],
    explicit_id: uuid.UUID | None,
    scheme_version_id: uuid.UUID,
    on_date: date,
    repository,
) -> RuleSet:
    if explicit_id is not None:
        rule_set = repository.get_rule_set(explicit_id)
        if (
            rule_set is None
            or rule_set.scheme_version_id != scheme_version_id
            or rule_set.verification_status.value != "verified"
            or rule_set.effective_from > on_date
            or (rule_set.effective_to is not None and rule_set.effective_to <= on_date)
        ):
            raise NotFound("Verified rule set not found for this scheme version")
        return rule_set

    if not rule_sets:
        raise NotFound(
            "No verified, effective rule set is recorded for this scheme version"
        )
    if len(rule_sets) > 1:
        from app.core.errors import Conflict

        raise Conflict(
            "More than one verified rule set is effective for this scheme version. "
            "Select one explicitly; the engine will not silently choose."
        )
    return rule_sets[0]


def resolve_guideline_document(
    *,
    documents: list[GuidelineDocument],
    explicit_id: uuid.UUID | None,
    scheme_version_id: uuid.UUID,
) -> GuidelineDocument:
    if explicit_id is not None:
        for document in documents:
            if document.id == explicit_id:
                return document
        raise NotFound("Verified guideline document not found for this scheme version")
    if not documents:
        raise NotFound(
            "No verified guideline document is recorded for this scheme version"
        )
    return max(
        documents,
        key=lambda item: (item.effective_from or date.min, str(item.id)),
    )


def citation_from_clause(clause: GuidelineClause | None) -> CitationResponse | None:
    if clause is None:
        return None
    document = clause.guideline_document
    source = document.source_record if document else None
    scheme_version = document.scheme_version if document else None
    scheme = scheme_version.scheme if scheme_version else None
    return CitationResponse(
        guideline_document_id=str(document.id) if document else "",
        document_title=document.title if document else "",
        scheme_id=str(scheme.id) if scheme else None,
        scheme_name=scheme.name if scheme else None,
        scheme_version_id=str(scheme_version.id) if scheme_version else None,
        guideline_version=document.version_label if document else None,
        source_url=source.url if source else None,
        clause_id=str(clause.id),
        clause_no=clause.clause_no,
        page_from=clause.page_from,
        page_to=clause.page_to,
        section_title=clause.heading,
        effective_from=(
            document.effective_from.isoformat()
            if document and document.effective_from
            else None
        ),
        effective_to=(
            document.effective_to.isoformat()
            if document and document.effective_to
            else None
        ),
        verification_status=(
            document.verification_status.value if document else "unknown"
        ),
        is_synthetic=bool(document.is_synthetic) if document else False,
        excerpt=clause.text[:360],
    )


def citation_from_retrieval(citation: Citation) -> CitationResponse:
    return CitationResponse(
        guideline_document_id=citation.guideline_document_id,
        document_title=citation.document_title,
        scheme_id=citation.scheme_id,
        scheme_name=citation.scheme_name,
        scheme_version_id=citation.scheme_version_id,
        guideline_version=citation.guideline_version,
        source_url=citation.source_url,
        clause_id=citation.clause_id,
        clause_no=citation.clause_no,
        page_from=citation.page_from,
        page_to=citation.page_to,
        section_title=citation.section_title,
        effective_from=citation.effective_from,
        effective_to=citation.effective_to,
        verification_status=citation.verification_status,
        is_synthetic=citation.is_synthetic,
        excerpt=citation.excerpt,
    )


def rule_citation(rule: Rule) -> CitationResponse | None:
    return citation_from_clause(rule.clause)


def citation_snapshot(citation: CitationResponse) -> dict[str, Any]:
    return citation.model_dump(mode="json")


__all__ = [
    "CONFIDENT_FACT_THRESHOLD",
    "assessment_day",
    "build_profile",
    "build_rule_inputs",
    "citation_from_clause",
    "citation_from_retrieval",
    "citation_snapshot",
    "evidence_document_for",
    "load_project",
    "present_evidence_codes",
    "project_documents",
    "project_facts",
    "require_project_write",
    "resolve_guideline_document",
    "resolve_rule_set",
    "rule_citation",
    "unconfirmed_fact_keys",
    "usable_facts",
]
