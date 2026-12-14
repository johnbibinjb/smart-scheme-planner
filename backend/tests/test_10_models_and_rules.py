"""ORM metadata and deterministic rule-evaluator tests.

These do not need PostgreSQL. They prove that every deployed table is mapped and
that rule evaluation can only produce PASS/FAIL/PENDING from allow-listed
operators, with missing information never becoming PASS.
"""

from __future__ import annotations

import pytest

from app.models import Base
from app.rules import InvalidRuleExpression, RuleStatus, evaluate_rule

EXPECTED_TABLES = {
    "users",
    "roles",
    "user_roles",
    "projects",
    "project_documents",
    "schemes",
    "scheme_versions",
    "guideline_documents",
    "rule_sets",
    "rules",
    "assessment_runs",
    "check_results",
    "planning_runs",
    "recommendations",
    "comparisons",
    "convergence_assessments",
    "roadmaps",
    "reports",
    "audit_events",
    "processing_jobs",
}


def test_every_deployed_table_is_mapped() -> None:
    assert EXPECTED_TABLES <= set(Base.metadata.tables)
    assert len(Base.metadata.tables) == 51


EXPRESSION = {
    "op": "gte",
    "left": {"var": "project.estimated_cost"},
    "right": {"const": 500_000},
}
REQUIRED_INPUTS = [{"key": "project.estimated_cost", "type": "number"}]
EVIDENCE = {"documents": ["dpr"]}


def _evaluate(inputs: dict, evidence_present: list[str] | None = None):
    return evaluate_rule(
        required_inputs=REQUIRED_INPUTS,
        expression=EXPRESSION,
        expected_evidence=EVIDENCE,
        inputs=inputs,
        evidence_present=evidence_present or [],
    )


def test_verified_condition_with_evidence_passes() -> None:
    result = _evaluate({"project": {"estimated_cost": 750_000}}, ["dpr"])
    assert result.status is RuleStatus.PASS
    assert result.missing_inputs == ()
    assert result.missing_evidence == ()


def test_condition_that_is_false_fails_even_without_evidence() -> None:
    result = _evaluate({"project": {"estimated_cost": 250_000}}, [])
    assert result.status is RuleStatus.FAIL
    assert result.inputs_used == {"project.estimated_cost": 250_000}


def test_missing_required_input_is_pending() -> None:
    result = _evaluate({"project": {}}, [])
    assert result.status is RuleStatus.PENDING
    assert result.missing_inputs == ("project.estimated_cost",)


def test_satisfied_condition_without_evidence_is_pending_not_pass() -> None:
    result = _evaluate({"project": {"estimated_cost": 750_000}}, [])
    assert result.status is RuleStatus.PENDING
    assert result.missing_evidence == ("dpr",)
    assert "evidence" in result.reason.lower()


def test_null_input_is_treated_as_missing() -> None:
    result = _evaluate({"project": {"estimated_cost": None}}, ["dpr"])
    assert result.status is RuleStatus.PENDING


def test_mixed_type_comparison_is_pending_not_guessed() -> None:
    result = _evaluate({"project": {"estimated_cost": "not-a-number"}}, ["dpr"])
    assert result.status is RuleStatus.PENDING
    assert "compare" in result.reason.lower()


def test_incomparable_string_dates_are_not_coerced() -> None:
    result = evaluate_rule(
        required_inputs=["project.start_date"],
        expression={
            "op": "gte",
            "left": {"var": "project.start_date"},
            "right": {"const": "2026-01-01"},
        },
        expected_evidence={},
        inputs={"project": {"start_date": 20260101}},
    )
    assert result.status is RuleStatus.PENDING


def test_and_short_circuits_false_across_missing_inputs() -> None:
    result = evaluate_rule(
        required_inputs=[],
        expression={
            "op": "and",
            "args": [
                {"op": "eq", "left": {"var": "project.status"}, "right": {"const": "draft"}},
                {"op": "eq", "left": {"var": "project.unknown"}, "right": {"const": 1}},
            ],
        },
        expected_evidence={},
        inputs={"project": {"status": "archived"}},
    )
    assert result.status is RuleStatus.FAIL


def test_or_with_one_false_and_one_missing_is_pending() -> None:
    result = evaluate_rule(
        required_inputs=[],
        expression={
            "op": "or",
            "args": [
                {"op": "eq", "left": {"var": "project.status"}, "right": {"const": "draft"}},
                {"op": "eq", "left": {"var": "project.unknown"}, "right": {"const": 1}},
            ],
        },
        expected_evidence={},
        inputs={"project": {"status": "archived"}},
    )
    assert result.status is RuleStatus.PENDING


def test_not_with_missing_argument_is_pending() -> None:
    result = evaluate_rule(
        required_inputs=[],
        expression={
            "op": "not",
            "arg": {"op": "eq", "left": {"var": "project.flag"}, "right": {"const": True}},
        },
        expected_evidence={},
        inputs={},
    )
    assert result.status is RuleStatus.PENDING


def test_between_requires_both_bounds() -> None:
    expression = {
        "op": "between",
        "left": {"var": "project.area"},
        "min": {"const": 1},
        "max": {"const": 10},
    }
    passing = evaluate_rule(
        required_inputs=[],
        expression=expression,
        expected_evidence={},
        inputs={"project": {"area": 5}},
    )
    missing = evaluate_rule(
        required_inputs=[],
        expression=expression,
        expected_evidence={},
        inputs={},
    )
    assert passing.status is RuleStatus.PASS
    assert missing.status is RuleStatus.PENDING


def test_contains_and_exists_use_allow_listed_operators() -> None:
    contains = evaluate_rule(
        required_inputs=[],
        expression={
            "op": "contains",
            "left": {"var": "project.activities"},
            "right": {"const": "solar"},
        },
        expected_evidence={},
        inputs={"project": {"activities": ["solar", "water"]}},
    )
    exists = evaluate_rule(
        required_inputs=[],
        expression={"op": "exists", "operand": {"var": "project.title"}},
        expected_evidence={},
        inputs={"project": {"title": "Synthetic"}},
    )
    assert contains.status is RuleStatus.PASS
    assert exists.status is RuleStatus.PASS


@pytest.mark.parametrize(
    "expression",
    [
        {"op": "exec", "cmd": "os.system('echo unsafe')"},
        {"op": "gte", "left": {"const": 1}},
        "project.estimated_cost >= 500000",
        {"op": "and", "args": []},
        {"op": "in", "left": {"const": "x"}, "right": {"const": "not-a-list"}},
    ],
)
def test_non_allow_listed_or_malformed_expressions_are_rejected(expression) -> None:
    with pytest.raises(InvalidRuleExpression):
        evaluate_rule(
            required_inputs=[],
            expression=expression,
            expected_evidence={},
            inputs={},
        )


def test_malformed_required_inputs_are_rejected() -> None:
    with pytest.raises(InvalidRuleExpression):
        evaluate_rule(
            required_inputs=[{"name": "project.estimated_cost"}],
            expression=EXPRESSION,
            expected_evidence={},
            inputs={"project": {"estimated_cost": 750_000}},
        )


def test_malformed_evidence_declaration_is_rejected_only_when_needed() -> None:
    with pytest.raises(InvalidRuleExpression):
        evaluate_rule(
            required_inputs=REQUIRED_INPUTS,
            expression=EXPRESSION,
            expected_evidence={"documents": "dpr"},
            inputs={"project": {"estimated_cost": 750_000}},
        )
