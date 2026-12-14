"""Deterministic financial validation.

No value in this module comes from an LLM. Unknown or unverified amounts remain
PENDING; a calculated funding ceiling is labelled indicative, never approved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

ZERO = Decimal(0)
HUNDRED = Decimal(100)


@dataclass(frozen=True)
class FundingConditionInput:
    component: str
    central_share_pct: Decimal | None = None
    state_share_pct: Decimal | None = None
    beneficiary_share_pct: Decimal | None = None
    max_amount: Decimal | None = None
    unit_basis: str | None = None


@dataclass(frozen=True)
class FinancialCheck:
    key: str
    status: str
    reason: str
    amount: Decimal | None = None


@dataclass(frozen=True)
class FinancialValidation:
    project_cost: Decimal | None
    budget_component_total: Decimal | None
    funding_requirement: Decimal | None
    indicative_funding_ceiling: Decimal | None
    checks: tuple[FinancialCheck, ...] = field(default_factory=tuple)

    @property
    def status(self) -> str:
        statuses = {check.status for check in self.checks}
        if "FAIL" in statuses:
            return "FAIL"
        if "PENDING" in statuses or not self.checks:
            return "PENDING"
        return "PASS"

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "project_cost": _text(self.project_cost),
            "budget_component_total": _text(self.budget_component_total),
            "funding_requirement": _text(self.funding_requirement),
            "indicative_funding_ceiling": _text(self.indicative_funding_ceiling),
            "checks": [
                {
                    "key": check.key,
                    "status": check.status,
                    "reason": check.reason,
                    "amount": _text(check.amount),
                }
                for check in self.checks
            ],
        }


def validate_finances(
    *,
    project_cost: Decimal | None,
    budget_components: list[tuple[str, Decimal]],
    funding_conditions: list[FundingConditionInput],
    confirmed_funding_requirement: Decimal | None = None,
) -> FinancialValidation:
    checks: list[FinancialCheck] = []
    budget_total = sum((amount for _, amount in budget_components), ZERO) if budget_components else None

    if project_cost is None or project_cost <= ZERO:
        checks.append(
            FinancialCheck(
                key="project_cost",
                status="PENDING",
                reason="A positive verified project cost is required for financial checks.",
            )
        )
    else:
        checks.append(
            FinancialCheck(
                key="project_cost",
                status="PASS",
                reason="A positive project cost is recorded.",
                amount=project_cost,
            )
        )

    if budget_total is None:
        checks.append(
            FinancialCheck(
                key="budget_components",
                status="PENDING",
                reason="No budget components are recorded.",
            )
        )
    elif project_cost is not None and budget_total > project_cost:
        checks.append(
            FinancialCheck(
                key="budget_components",
                status="FAIL",
                reason="Budget components exceed the recorded project cost.",
                amount=budget_total,
            )
        )
    else:
        checks.append(
            FinancialCheck(
                key="budget_components",
                status="PASS",
                reason="Budget components do not exceed the recorded project cost.",
                amount=budget_total,
            )
        )

    ceiling: Decimal | None = None
    if project_cost is None or project_cost <= ZERO:
        checks.append(
            FinancialCheck(
                key="funding_ceiling",
                status="PENDING",
                reason="The funding ceiling cannot be calculated without project cost.",
            )
        )
    elif not funding_conditions:
        checks.append(
            FinancialCheck(
                key="funding_ceiling",
                status="PENDING",
                reason="No verified funding condition is recorded for this scheme version.",
            )
        )
    else:
        shares = [
            (condition.central_share_pct or ZERO) + (condition.state_share_pct or ZERO)
            for condition in funding_conditions
            if condition.central_share_pct is not None or condition.state_share_pct is not None
        ]
        if not shares:
            checks.append(
                FinancialCheck(
                    key="funding_ceiling",
                    status="PENDING",
                    reason="Funding shares are not recorded; a ceiling cannot be calculated.",
                )
            )
        else:
            share = max(shares)
            calculated = (project_cost * share / HUNDRED).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            applicable_caps = [
                condition.max_amount
                for condition in funding_conditions
                if condition.max_amount is not None
            ]
            ceiling = min(calculated, *applicable_caps) if applicable_caps else calculated
            checks.append(
                FinancialCheck(
                    key="funding_ceiling",
                    status="PASS",
                    reason=(
                        "Indicative funding ceiling calculated from recorded shares"
                        + (" and capped by the recorded maximum." if applicable_caps else ".")
                    ),
                    amount=ceiling,
                )
            )

    if confirmed_funding_requirement is not None:
        if ceiling is None:
            checks.append(
                FinancialCheck(
                    key="funding_requirement",
                    status="PENDING",
                    reason="The confirmed funding requirement cannot be compared yet.",
                    amount=confirmed_funding_requirement,
                )
            )
        elif confirmed_funding_requirement > ceiling:
            checks.append(
                FinancialCheck(
                    key="funding_requirement",
                    status="FAIL",
                    reason="The confirmed funding requirement exceeds the indicative ceiling.",
                    amount=confirmed_funding_requirement,
                )
            )
        else:
            checks.append(
                FinancialCheck(
                    key="funding_requirement",
                    status="PASS",
                    reason="The confirmed funding requirement is within the indicative ceiling.",
                    amount=confirmed_funding_requirement,
                )
            )

    return FinancialValidation(
        project_cost=project_cost,
        budget_component_total=budget_total,
        funding_requirement=confirmed_funding_requirement,
        indicative_funding_ceiling=ceiling,
        checks=tuple(checks),
    )


def _text(value: Decimal | None) -> str | None:
    return format(value, "f") if value is not None else None


__all__ = [
    "FinancialCheck",
    "FinancialValidation",
    "FundingConditionInput",
    "validate_finances",
]
