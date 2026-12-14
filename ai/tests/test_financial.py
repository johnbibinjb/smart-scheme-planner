"""Financial checks remain PENDING or FAIL when values are missing or exceed limits."""

from __future__ import annotations

from decimal import Decimal

from ai.compliance.financial import FundingConditionInput, validate_finances


def _checks(validation) -> dict[str, object]:
    return {check.key: check for check in validation.checks}


def test_missing_project_cost_keeps_financial_checks_pending() -> None:
    validation = validate_finances(
        project_cost=None,
        budget_components=[],
        funding_conditions=[],
    )

    assert validation.status == "PENDING"
    checks = _checks(validation)
    assert checks["project_cost"].status == "PENDING"
    assert checks["budget_components"].status == "PENDING"
    assert checks["funding_ceiling"].status == "PENDING"


def test_budget_above_the_project_cost_fails() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[("Synthetic works", Decimal(1200))],
        funding_conditions=[],
    )

    assert validation.status == "FAIL"
    assert _checks(validation)["budget_components"].status == "FAIL"
    assert "exceed" in _checks(validation)["budget_components"].reason


def test_budget_equal_to_the_project_cost_passes() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[("Synthetic works", Decimal(600)), ("Synthetic goods", Decimal(400))],
        funding_conditions=[],
    )
    assert _checks(validation)["budget_components"].status == "PASS"
    assert validation.budget_component_total == Decimal(1000)


def test_funding_ceiling_uses_the_highest_central_and_state_share() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[],
        funding_conditions=[
            FundingConditionInput(
                component="Synthetic grant",
                central_share_pct=Decimal(60),
                state_share_pct=Decimal(30),
            )
        ],
    )

    assert validation.indicative_funding_ceiling == Decimal("900.00")
    ceiling = _checks(validation)["funding_ceiling"]
    assert ceiling.status == "PASS"
    assert "Indicative" in ceiling.reason
    assert validation.as_dict()["indicative_funding_ceiling"] == "900.00"


def test_recorded_maximum_caps_the_indicative_ceiling() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[],
        funding_conditions=[
            FundingConditionInput(
                component="Synthetic grant",
                central_share_pct=Decimal(90),
                max_amount=Decimal(500),
            )
        ],
    )

    assert validation.indicative_funding_ceiling == Decimal(500)
    assert "capped" in _checks(validation)["funding_ceiling"].reason


def test_funding_requirement_is_compared_with_the_ceiling() -> None:
    conditions = [
        FundingConditionInput(component="Synthetic grant", central_share_pct=Decimal(90))
    ]
    within = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[("Synthetic works", Decimal(1000))],
        funding_conditions=conditions,
        confirmed_funding_requirement=Decimal(800),
    )
    above = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[("Synthetic works", Decimal(1000))],
        funding_conditions=conditions,
        confirmed_funding_requirement=Decimal(950),
    )

    assert within.status == "PASS"
    assert _checks(within)["funding_requirement"].status == "PASS"
    assert above.status == "FAIL"
    assert _checks(above)["funding_requirement"].status == "FAIL"


def test_missing_funding_conditions_leave_the_ceiling_pending() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[],
        funding_conditions=[],
    )

    assert _checks(validation)["funding_ceiling"].status == "PENDING"
    assert "No verified funding condition" in _checks(validation)["funding_ceiling"].reason


def test_beneficiary_share_alone_does_not_create_a_ceiling() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[],
        funding_conditions=[
            FundingConditionInput(
                component="Synthetic beneficiary contribution",
                beneficiary_share_pct=Decimal(20),
            )
        ],
    )

    assert validation.indicative_funding_ceiling is None
    assert _checks(validation)["funding_ceiling"].status == "PENDING"


def test_funding_requirement_without_a_ceiling_stays_pending() -> None:
    validation = validate_finances(
        project_cost=None,
        budget_components=[],
        funding_conditions=[],
        confirmed_funding_requirement=Decimal(500),
    )

    assert _checks(validation)["funding_requirement"].status == "PENDING"


def test_fail_takes_precedence_over_pending() -> None:
    validation = validate_finances(
        project_cost=Decimal(1000),
        budget_components=[("Synthetic works", Decimal(1200))],
        funding_conditions=[],
    )

    assert validation.status == "FAIL"
