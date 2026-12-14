"""Deterministic convergence assessment from explicit catalogue rules.

No rule means ``insufficient_evidence``. Only a verified rule may produce a
permitted or prohibited outcome. Free-text conditions are never assumed met.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

PERMITTED = "permitted"
RESTRICTED = "restricted"
PROHIBITED = "prohibited"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"


@dataclass(frozen=True)
class ConvergenceRuleView:
    rule_id: str
    outcome: str
    verification_status: str
    conditions_text: str | None = None
    max_combined_pct: Decimal | None = None
    clause_id: str | None = None
    clause_no: str | None = None
    document_title: str | None = None
    page_from: int | None = None
    source_url: str | None = None
    is_synthetic: bool = False

    def citation(self) -> dict[str, object] | None:
        if not self.clause_id and not self.document_title:
            return None
        return {
            "clause_id": self.clause_id,
            "clause_no": self.clause_no,
            "document_title": self.document_title,
            "page_from": self.page_from,
            "source_url": self.source_url,
            "is_synthetic": self.is_synthetic,
        }


@dataclass(frozen=True)
class ConvergenceDecision:
    outcome: str
    rationale: str
    rule_id: str | None = None
    conditions_text: str | None = None
    max_combined_pct: Decimal | None = None
    citation: dict[str, object] | None = None
    review_required: bool = False


def assess_convergence(
    rules: list[ConvergenceRuleView],
    *,
    combined_funding_pct: Decimal | None = None,
    conditions_confirmed: bool | None = None,
) -> ConvergenceDecision:
    """Resolve one scheme-version pair.

    ``conditions_confirmed`` must be an officer confirmation. ``None`` means the
    condition has not been checked, so a conditional permission is restricted.
    """

    if not rules:
        return ConvergenceDecision(
            outcome=INSUFFICIENT_EVIDENCE,
            rationale=(
                "No explicit convergence rule is recorded for this scheme pair. "
                "Convergence cannot be assumed and requires human review."
            ),
            review_required=True,
        )

    verified = [rule for rule in rules if rule.verification_status == "verified"]
    if not verified:
        return ConvergenceDecision(
            outcome=INSUFFICIENT_EVIDENCE,
            rationale=(
                "Convergence rules exist but none are verified and effective. "
                "An unverified rule cannot support a planning decision."
            ),
            review_required=True,
        )

    outcomes = {rule.outcome for rule in verified}
    if len(outcomes) > 1:
        return ConvergenceDecision(
            outcome=INSUFFICIENT_EVIDENCE,
            rationale=(
                "Conflicting verified convergence rules exist for this pair. "
                "A human reviewer must resolve the conflict."
            ),
            review_required=True,
        )

    rule = min(verified, key=lambda item: item.rule_id)
    citation = rule.citation()

    if rule.outcome == PROHIBITED:
        return ConvergenceDecision(
            outcome=PROHIBITED,
            rationale=(
                "The verified guideline prohibits combining these schemes. "
                "Double funding must not be proposed."
                + (f" Recorded condition: {rule.conditions_text}" if rule.conditions_text else "")
            ),
            rule_id=rule.rule_id,
            conditions_text=rule.conditions_text,
            max_combined_pct=rule.max_combined_pct,
            citation=citation,
        )

    if rule.outcome not in {PERMITTED, RESTRICTED}:
        return ConvergenceDecision(
            outcome=INSUFFICIENT_EVIDENCE,
            rationale="The recorded convergence outcome is not recognised.",
            rule_id=rule.rule_id,
            citation=citation,
            review_required=True,
        )

    if rule.max_combined_pct is not None:
        if combined_funding_pct is None:
            return ConvergenceDecision(
                outcome=RESTRICTED,
                rationale=(
                    "The rule permits convergence only within a combined funding "
                    f"ceiling of {rule.max_combined_pct}%. The combined share has not "
                    "been confirmed, so the permission is conditional."
                ),
                rule_id=rule.rule_id,
                conditions_text=rule.conditions_text,
                max_combined_pct=rule.max_combined_pct,
                citation=citation,
            )
        if combined_funding_pct > rule.max_combined_pct:
            return ConvergenceDecision(
                outcome=RESTRICTED,
                rationale=(
                    "The proposed combined funding share "
                    f"({combined_funding_pct}%) exceeds the recorded ceiling of "
                    f"{rule.max_combined_pct}%."
                ),
                rule_id=rule.rule_id,
                conditions_text=rule.conditions_text,
                max_combined_pct=rule.max_combined_pct,
                citation=citation,
            )

    if rule.conditions_text and conditions_confirmed is not True:
        return ConvergenceDecision(
            outcome=RESTRICTED,
            rationale=(
                "The verified rule permits convergence subject to conditions that "
                "have not been confirmed by an officer: " + rule.conditions_text
            ),
            rule_id=rule.rule_id,
            conditions_text=rule.conditions_text,
            max_combined_pct=rule.max_combined_pct,
            citation=citation,
        )

    return ConvergenceDecision(
        outcome=PERMITTED,
        rationale=(
            "The verified guideline permits this combination"
            + (" and the recorded conditions were confirmed." if rule.conditions_text else ".")
        ),
        rule_id=rule.rule_id,
        conditions_text=rule.conditions_text,
        max_combined_pct=rule.max_combined_pct,
        citation=citation,
    )


__all__ = [
    "INSUFFICIENT_EVIDENCE",
    "PERMITTED",
    "PROHIBITED",
    "RESTRICTED",
    "ConvergenceDecision",
    "ConvergenceRuleView",
    "assess_convergence",
]
