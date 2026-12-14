"""Constrained business-rule evaluator.

Rules are data, not code. Only the operators in :data:`OPERATORS` can execute,
all missing inputs resolve to ``PENDING``, and a logical ``PASS`` without its
declared evidence is downgraded to ``PENDING`` (AGENTS.md sections 2.3–2.4 and
docs/business-rules/rule-model.md).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID


class RuleStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"


class InvalidRuleExpression(ValueError):
    """The stored rule is not in the allow-listed expression grammar."""


@dataclass(frozen=True)
class RuleEvaluation:
    status: RuleStatus
    reason: str
    inputs_used: dict[str, Any] = field(default_factory=dict)
    missing_inputs: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()


class _Missing:
    def __repr__(self) -> str:  # pragma: no cover - debug only
        return "<missing>"


MISSING = _Missing()

COMPARISON_OPERATORS = {"eq", "neq", "gt", "gte", "lt", "lte"}
LOGICAL_OPERATORS = {"and", "or", "not"}
OTHER_OPERATORS = {"in", "not_in", "contains", "exists", "between"}
OPERATORS = COMPARISON_OPERATORS | LOGICAL_OPERATORS | OTHER_OPERATORS


@dataclass(frozen=True)
class _Outcome:
    truth: bool | None  # None means undecidable with current evidence
    reason: str
    missing: tuple[str, ...] = ()


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Mapping):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _read_path(inputs: Mapping[str, Any], path: str) -> Any:
    if not isinstance(path, str) or not path:
        raise InvalidRuleExpression("variable path must be a non-empty string")
    current: Any = inputs
    for part in path.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return MISSING
        current = current[part]
    return MISSING if current is None else current


def _resolve(operand: Any, inputs: Mapping[str, Any]) -> tuple[Any, tuple[str, ...]]:
    if not isinstance(operand, Mapping) or len(operand) != 1:
        raise InvalidRuleExpression("operand must contain exactly one of 'var' or 'const'")
    if "var" in operand:
        path = operand["var"]
        value = _read_path(inputs, path)
        return value, (path,) if value is MISSING else ()
    if "const" in operand:
        return operand["const"], ()
    raise InvalidRuleExpression("operand must contain exactly one of 'var' or 'const'")


def _decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    return None


def _compare(operator: str, left: Any, right: Any) -> bool | None:
    if operator == "eq":
        return left == right
    if operator == "neq":
        return left != right

    left_number, right_number = _decimal(left), _decimal(right)
    if left_number is not None and right_number is not None:
        if operator == "gt":
            return left_number > right_number
        if operator == "gte":
            return left_number >= right_number
        if operator == "lt":
            return left_number < right_number
        if operator == "lte":
            return left_number <= right_number

    # Strings may be compared only when both sides are strings; mixed or
    # non-numeric ordering is undecidable rather than a guessed FAIL.
    if isinstance(left, str) and isinstance(right, str):
        if operator == "gt":
            return left > right
        if operator == "gte":
            return left >= right
        if operator == "lt":
            return left < right
        if operator == "lte":
            return left <= right
    return None


def _eval(expression: Any, inputs: Mapping[str, Any]) -> _Outcome:
    if not isinstance(expression, Mapping):
        raise InvalidRuleExpression("expression must be an object")
    operator = expression.get("op")
    if operator not in OPERATORS:
        raise InvalidRuleExpression(f"operator is not allow-listed: {operator!r}")

    if operator in LOGICAL_OPERATORS:
        return _eval_logical(operator, expression, inputs)

    if operator in COMPARISON_OPERATORS:
        left, missing_left = _resolve(expression.get("left"), inputs)
        right, missing_right = _resolve(expression.get("right"), inputs)
        missing = missing_left + missing_right
        if missing:
            return _Outcome(None, f"Missing input: {', '.join(missing)}", missing)
        result = _compare(operator, left, right)
        if result is None:
            return _Outcome(None, "Values cannot be compared deterministically")
        return _Outcome(result, f"{left!r} {operator} {right!r} is {result}")

    if operator in {"in", "not_in"}:
        left, missing_left = _resolve(expression.get("left"), inputs)
        right, missing_right = _resolve(expression.get("right"), inputs)
        missing = missing_left + missing_right
        if missing:
            return _Outcome(None, f"Missing input: {', '.join(missing)}", missing)
        if not isinstance(right, (list, tuple)):
            raise InvalidRuleExpression(f"{operator} requires a list on the right")
        result = left in right
        if operator == "not_in":
            result = not result
        return _Outcome(result, f"membership check is {result}")

    if operator == "contains":
        left, missing_left = _resolve(expression.get("left"), inputs)
        right, missing_right = _resolve(expression.get("right"), inputs)
        missing = missing_left + missing_right
        if missing:
            return _Outcome(None, f"Missing input: {', '.join(missing)}", missing)
        if isinstance(left, (str, list, tuple)):
            return _Outcome(right in left, f"containment check is {right in left}")
        return _Outcome(None, "Left value does not support containment")

    if operator == "exists":
        value, missing = _resolve(expression.get("operand", expression.get("left")), inputs)
        if missing:
            return _Outcome(None, f"Missing input: {', '.join(missing)}", missing)
        return _Outcome(True, "value is present")

    if operator == "between":
        value, missing_value = _resolve(expression.get("left"), inputs)
        lower, missing_lower = _resolve(expression.get("min"), inputs)
        upper, missing_upper = _resolve(expression.get("max"), inputs)
        missing = missing_value + missing_lower + missing_upper
        if missing:
            return _Outcome(None, f"Missing input: {', '.join(missing)}", missing)
        ge = _compare("gte", value, lower)
        le = _compare("lte", value, upper)
        if ge is None or le is None:
            return _Outcome(None, "Values cannot be compared deterministically")
        result = bool(ge and le)
        return _Outcome(result, f"range check is {result}")

    raise InvalidRuleExpression(f"unsupported operator: {operator!r}")


def _eval_logical(operator: str, expression: Mapping[str, Any], inputs: Mapping[str, Any]) -> _Outcome:
    if operator == "not":
        outcome = _eval(expression.get("arg"), inputs)
        if outcome.truth is None:
            return outcome
        return _Outcome(not outcome.truth, f"not ({outcome.reason})")

    args = expression.get("args")
    if not isinstance(args, list) or not args:
        raise InvalidRuleExpression(f"{operator} requires a non-empty 'args' list")
    outcomes = [_eval(arg, inputs) for arg in args]
    missing = tuple(dict.fromkeys(key for outcome in outcomes for key in outcome.missing))

    if operator == "and":
        if any(outcome.truth is False for outcome in outcomes):
            return _Outcome(False, "at least one condition is false", missing)
        if any(outcome.truth is None for outcome in outcomes):
            return _Outcome(None, "at least one condition is undecidable", missing)
        return _Outcome(True, "all conditions are true")

    if any(outcome.truth is True for outcome in outcomes):
        return _Outcome(True, "at least one condition is true", missing)
    if any(outcome.truth is None for outcome in outcomes):
        return _Outcome(None, "at least one condition is undecidable", missing)
    return _Outcome(False, "all conditions are false")


def _required_keys(required_inputs: Sequence[Any]) -> list[str]:
    keys: list[str] = []
    for item in required_inputs:
        if isinstance(item, str):
            keys.append(item)
        elif isinstance(item, Mapping) and isinstance(item.get("key"), str):
            keys.append(item["key"])
        else:
            raise InvalidRuleExpression("required_inputs entries must name a key")
    return keys


def _collect_variables(expression: Any, found: set[str]) -> None:
    if isinstance(expression, Mapping):
        if isinstance(expression.get("var"), str):
            found.add(expression["var"])
        for value in expression.values():
            _collect_variables(value, found)
    elif isinstance(expression, list):
        for item in expression:
            _collect_variables(item, found)


def _evidence_documents(expected_evidence: Mapping[str, Any]) -> list[str]:
    documents = expected_evidence.get("documents", [])
    if not isinstance(documents, list) or not all(isinstance(item, str) for item in documents):
        raise InvalidRuleExpression("expected_evidence.documents must be a list of strings")
    return documents


def evaluate_rule(
    *,
    required_inputs: Sequence[Any],
    expression: Mapping[str, Any],
    expected_evidence: Mapping[str, Any] | None,
    inputs: Mapping[str, Any],
    evidence_present: Sequence[str] = (),
) -> RuleEvaluation:
    """Evaluate one verified rule against declared inputs and evidence.

    The function is pure: the same inputs always produce the same result.
    """

    required_keys = _required_keys(required_inputs)
    missing_inputs = tuple(key for key in required_keys if _read_path(inputs, key) is MISSING)
    if missing_inputs:
        return RuleEvaluation(
            status=RuleStatus.PENDING,
            reason=f"Required input is missing: {', '.join(missing_inputs)}",
            inputs_used={key: _json_safe(inputs[key]) for key in required_keys if key in inputs},
            missing_inputs=missing_inputs,
        )

    variables: set[str] = set()
    _collect_variables(expression, variables)
    outcome = _eval(expression, inputs)
    inputs_used = {}
    for key in sorted(variables | set(required_keys)):
        value = _read_path(inputs, key)
        if value is not MISSING:
            inputs_used[key] = _json_safe(value)

    if outcome.truth is None:
        return RuleEvaluation(
            status=RuleStatus.PENDING,
            reason=outcome.reason,
            inputs_used=inputs_used,
            missing_inputs=tuple(dict.fromkeys(outcome.missing)),
        )

    if outcome.truth is False:
        return RuleEvaluation(
            status=RuleStatus.FAIL,
            reason=outcome.reason,
            inputs_used=inputs_used,
        )

    evidence = _evidence_documents(expected_evidence or {})
    absent = tuple(document for document in evidence if document not in set(evidence_present))
    if absent:
        return RuleEvaluation(
            status=RuleStatus.PENDING,
            reason=(
                "The condition appears satisfied, but required evidence is missing: "
                + ", ".join(absent)
            ),
            inputs_used=inputs_used,
            missing_evidence=absent,
        )

    return RuleEvaluation(status=RuleStatus.PASS, reason=outcome.reason, inputs_used=inputs_used)


__all__ = [
    "InvalidRuleExpression",
    "RuleEvaluation",
    "RuleStatus",
    "evaluate_rule",
]
