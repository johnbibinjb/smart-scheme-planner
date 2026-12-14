"""Convergence is decided only by verified, explicit catalogue rules."""

from __future__ import annotations

from decimal import Decimal

from ai.scheme_planning.convergence import (
    INSUFFICIENT_EVIDENCE,
    PERMITTED,
    PROHIBITED,
    RESTRICTED,
    ConvergenceRuleView,
    assess_convergence,
)


def _rule(**overrides) -> ConvergenceRuleView:
    values = {
        "rule_id": "rule-a",
        "outcome": PERMITTED,
        "verification_status": "verified",
        "conditions_text": None,
        "max_combined_pct": None,
    }
    values.update(overrides)
    return ConvergenceRuleView(**values)


def test_no_rule_means_insufficient_evidence_and_human_review() -> None:
    decision = assess_convergence([])

    assert decision.outcome == INSUFFICIENT_EVIDENCE
    assert decision.rule_id is None
    assert decision.review_required is True
    assert "No explicit convergence rule" in decision.rationale


def test_unverified_rules_cannot_support_a_decision() -> None:
    decision = assess_convergence([_rule(verification_status="draft")])

    assert decision.outcome == INSUFFICIENT_EVIDENCE
    assert decision.review_required is True
    assert "none are verified" in decision.rationale


def test_conflicting_verified_outcomes_require_human_resolution() -> None:
    decision = assess_convergence(
        [
            _rule(rule_id="rule-a", outcome=PERMITTED),
            _rule(rule_id="rule-b", outcome=PROHIBITED),
        ]
    )

    assert decision.outcome == INSUFFICIENT_EVIDENCE
    assert decision.rule_id is None
    assert decision.review_required is True
    assert "Conflicting verified convergence rules" in decision.rationale


def test_prohibited_rule_blocks_convergence_and_cites_the_clause() -> None:
    decision = assess_convergence(
        [
            _rule(
                outcome=PROHIBITED,
                conditions_text="No double funding for the same activity.",
                clause_id="clause-1",
                clause_no="2.1",
                document_title="[SYNTHETIC] Guideline",
                page_from=4,
                source_url="https://example.invalid/guideline.pdf",
                is_synthetic=True,
            )
        ]
    )

    assert decision.outcome == PROHIBITED
    assert decision.rule_id == "rule-a"
    assert "prohibits combining" in decision.rationale
    assert decision.citation == {
        "clause_id": "clause-1",
        "clause_no": "2.1",
        "document_title": "[SYNTHETIC] Guideline",
        "page_from": 4,
        "source_url": "https://example.invalid/guideline.pdf",
        "is_synthetic": True,
    }


def test_permitted_rule_with_an_unconfirmed_ceiling_is_restricted() -> None:
    decision = assess_convergence([_rule(max_combined_pct=Decimal(90))])

    assert decision.outcome == RESTRICTED
    assert decision.max_combined_pct == Decimal(90)
    assert "has not been confirmed" in decision.rationale


def test_permitted_rule_within_the_ceiling_is_permitted() -> None:
    decision = assess_convergence(
        [_rule(max_combined_pct=Decimal(90))],
        combined_funding_pct=Decimal(80),
    )

    assert decision.outcome == PERMITTED
    assert decision.rule_id == "rule-a"


def test_permitted_rule_above_the_ceiling_is_restricted() -> None:
    decision = assess_convergence(
        [_rule(max_combined_pct=Decimal(90))],
        combined_funding_pct=Decimal(95),
    )

    assert decision.outcome == RESTRICTED
    assert "exceeds the recorded ceiling" in decision.rationale


def test_conditions_require_officer_confirmation() -> None:
    rule = _rule(conditions_text="No overlapping activity is funded twice.")

    unconfirmed = assess_convergence([rule])
    confirmed = assess_convergence([rule], conditions_confirmed=True)

    assert unconfirmed.outcome == RESTRICTED
    assert "have not been confirmed" in unconfirmed.rationale
    assert confirmed.outcome == PERMITTED
    assert "conditions were confirmed" in confirmed.rationale


def test_unknown_outcome_is_insufficient_evidence() -> None:
    decision = assess_convergence([_rule(outcome="maybe")])

    assert decision.outcome == INSUFFICIENT_EVIDENCE
    assert decision.rule_id == "rule-a"
    assert decision.review_required is True


def test_multiple_rules_with_the_same_outcome_choose_the_stable_rule_id() -> None:
    decision = assess_convergence(
        [
            _rule(rule_id="rule-b", outcome=PERMITTED),
            _rule(rule_id="rule-a", outcome=PERMITTED),
        ]
    )

    assert decision.outcome == PERMITTED
    assert decision.rule_id == "rule-a"


def test_citation_is_omitted_when_no_source_identity_is_recorded() -> None:
    assert assess_convergence([_rule()]).citation is None
