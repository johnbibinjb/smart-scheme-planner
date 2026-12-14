"""Deterministic required-document and missing-item checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

PASS = "PASS"
PENDING = "PENDING"


@dataclass(frozen=True)
class RequiredDocumentView:
    document_code: str
    name: str
    is_mandatory: bool = True
    stage: str = "application"
    issuer_authority: str | None = None
    clause_id: str | None = None


@dataclass(frozen=True)
class DocumentCheck:
    document_code: str
    name: str
    status: str
    is_mandatory: bool
    description: str
    corrective_action: str | None = None
    clause_id: str | None = None
    priority: int = 2

    @property
    def missing(self) -> bool:
        return self.status == PENDING


@dataclass(frozen=True)
class MissingItemDraft:
    item_type: Literal["document", "approval", "financial", "evidence", "data"]
    description: str
    corrective_action: str | None
    required_document_code: str | None = None
    priority: int = 3
    rule_id: str | None = None


@dataclass(frozen=True)
class RuleOutcomeView:
    rule_id: str
    rule_code: str
    category: str
    severity: str
    status: str
    reason: str
    missing_inputs: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    required_documents: tuple[str, ...] = ()


@dataclass(frozen=True)
class OutcomeMissingItems:
    items: tuple[MissingItemDraft, ...] = field(default_factory=tuple)


def check_required_documents(
    required: list[RequiredDocumentView],
    present_codes: set[str],
) -> tuple[DocumentCheck, ...]:
    """Match uploaded document types to catalogue requirements.

    A missing document is ``PENDING``; it is never assumed to exist.
    """

    normalised_present = {code.strip().lower() for code in present_codes if code}
    checks: list[DocumentCheck] = []
    for document in sorted(required, key=lambda item: (item.stage, item.name.lower())):
        code = document.document_code.strip().lower()
        if code in normalised_present:
            checks.append(
                DocumentCheck(
                    document_code=document.document_code,
                    name=document.name,
                    status=PASS,
                    is_mandatory=document.is_mandatory,
                    description=f"The required document '{document.name}' is uploaded.",
                    clause_id=document.clause_id,
                    priority=4 if not document.is_mandatory else 2,
                )
            )
            continue
        checks.append(
            DocumentCheck(
                document_code=document.document_code,
                name=document.name,
                status=PENDING,
                is_mandatory=document.is_mandatory,
                description=(
                    f"The required document '{document.name}' has not been uploaded."
                ),
                corrective_action=(
                    f"Upload {document.name}"
                    + (f" issued by {document.issuer_authority}" if document.issuer_authority else "")
                    + "."
                ),
                clause_id=document.clause_id,
                priority=1 if document.is_mandatory else 4,
            )
        )
    return tuple(checks)


def missing_items_for_outcome(outcome: RuleOutcomeView) -> OutcomeMissingItems:
    """Translate one deterministic outcome into typed, actionable missing items."""

    items: list[MissingItemDraft] = []
    blocking = outcome.severity == "blocking"
    base_priority = 1 if blocking else 3

    if outcome.status != "PENDING":
        return OutcomeMissingItems()

    for input_key in outcome.missing_inputs:
        items.append(
            MissingItemDraft(
                item_type="data",
                description=(
                    f"Rule {outcome.rule_code} needs the input '{input_key}' before it "
                    "can be evaluated."
                ),
                corrective_action=f"Enter or confirm the value for {input_key}.",
                priority=base_priority,
                rule_id=outcome.rule_id,
            )
        )

    for document_code in outcome.missing_evidence:
        item_type: Literal["document", "approval"] = (
            "approval"
            if outcome.category == "approval"
            else "document"
        )
        items.append(
            MissingItemDraft(
                item_type=item_type,
                description=(
                    f"Rule {outcome.rule_code} requires the evidence "
                    f"'{document_code}', which is not present."
                ),
                corrective_action=(
                    f"Obtain and upload the {document_code} evidence required by the rule."
                ),
                required_document_code=document_code,
                priority=base_priority,
                rule_id=outcome.rule_id,
            )
        )

    if outcome.category == "documentation" and not outcome.missing_evidence:
        for document_code in outcome.required_documents:
            items.append(
                MissingItemDraft(
                    item_type="document",
                    description=f"Rule {outcome.rule_code} requires '{document_code}'.",
                    corrective_action=f"Upload the {document_code} document.",
                    required_document_code=document_code,
                    priority=base_priority,
                    rule_id=outcome.rule_id,
                )
            )
    elif outcome.category == "approval" and not outcome.missing_evidence:
        items.append(
            MissingItemDraft(
                item_type="approval",
                description=f"Rule {outcome.rule_code} requires an approval record.",
                corrective_action="Upload the required approval or resolution.",
                priority=base_priority,
                rule_id=outcome.rule_id,
            )
        )
    elif outcome.category == "financial":
        items.append(
            MissingItemDraft(
                item_type="financial",
                description=(
                    f"Rule {outcome.rule_code} cannot be completed because a financial "
                    "fact is missing or unconfirmed."
                ),
                corrective_action="Provide or confirm the financial value used by the rule.",
                priority=base_priority,
                rule_id=outcome.rule_id,
            )
        )

    return OutcomeMissingItems(items=tuple(_deduplicate(items)))


def _deduplicate(items: list[MissingItemDraft]) -> list[MissingItemDraft]:
    seen: set[tuple[str, str, str | None]] = set()
    result: list[MissingItemDraft] = []
    for item in items:
        key = (item.item_type, item.description, item.required_document_code)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


__all__ = [
    "DocumentCheck",
    "MissingItemDraft",
    "OutcomeMissingItems",
    "RequiredDocumentView",
    "RuleOutcomeView",
    "check_required_documents",
    "missing_items_for_outcome",
]
