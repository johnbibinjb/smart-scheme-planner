"""Relevance scoring is deterministic, traceable and never an eligibility result."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ai.scheme_planning.scoring import (
    WEIGHTS,
    CandidateView,
    CriterionView,
    FundingView,
    ProjectProfile,
    rank_scored,
    score_candidate,
)


def _profile(**overrides) -> ProjectProfile:
    values = {
        "project_id": "project-synthetic",
        "title": "Solar rooftop lighting for panchayat buildings",
        "objective_text": "Install solar rooftop panels to reduce energy costs",
        "district": "Kanniyakumari",
        "block": "Agastheeswaram",
        "panchayat": "Synthetic Panchayat",
        "department": "Rural Development",
        "estimated_cost": Decimal(750000),
        "activities": ("solar rooftop installation",),
        "objectives": ("renewable energy",),
        "fiscal_year": "2026-27",
        "assessment_date": date(2026, 12, 12),
    }
    values.update(overrides)
    return ProjectProfile(**values)


def _candidate(**overrides) -> CandidateView:
    values = {
        "scheme_version_id": "version-a",
        "scheme_code": "SYN-TEST-01",
        "scheme_name": "Synthetic Solar Rooftop Scheme",
        "scheme_version_no": 1,
        "scheme_level": "state",
        "theme": "renewable energy",
        "department": "Rural Development",
        "effective_from": date(2026, 4, 1),
        "effective_to": None,
        "verification_status": "verified",
        "is_synthetic": True,
        "categories": ("renewable energy", "solar"),
        "eligibility_criteria": (
            CriterionView(
                code="SYN-CRIT-001",
                title="Synthetic cost threshold",
                description="Synthetic criterion.",
                is_mandatory=True,
            ),
        ),
        "permitted_activities": ("solar rooftop installation",),
        "funding_components": (
            FundingView(component="Synthetic grant", central_share_pct=Decimal(60)),
        ),
        "required_documents": ("dpr",),
    }
    values.update(overrides)
    return CandidateView(**values)


def test_weights_sum_to_one_and_components_reconcile_with_the_score() -> None:
    scored = score_candidate(_profile(), _candidate())

    assert sum(WEIGHTS.values()) == Decimal("1.0000")
    assert Decimal(0) <= scored.score <= Decimal(1)
    assert {component.criterion for component in scored.components} == set(WEIGHTS)
    assert sum(component.points for component in scored.components) == scored.score
    assert all(
        component.max_points == WEIGHTS[component.criterion]
        for component in scored.components
    )


def test_matching_activity_and_department_are_evidenced() -> None:
    scored = score_candidate(_profile(), _candidate())
    by_name = {component.criterion: component for component in scored.components}

    assert by_name["activity_match"].fraction > 0
    assert "Matched terms" in by_name["activity_match"].evidence
    assert by_name["department_match"].fraction == Decimal(1)
    assert "Rural Development" in by_name["department_match"].evidence
    assert by_name["coverage_match"].fraction == Decimal(1)
    assert "state" in by_name["coverage_match"].evidence


def test_missing_catalogue_groups_are_reported_without_inventing_data() -> None:
    candidate = _candidate(
        permitted_activities=(),
        categories=(),
        funding_components=(),
        required_documents=(),
    )
    scored = score_candidate(_profile(), candidate)
    by_name = {component.criterion: component for component in scored.components}

    assert by_name["activity_match"].points == Decimal(0)
    assert "No permitted activity is recorded" in by_name["activity_match"].evidence
    assert "No scheme category is recorded" in by_name["category_match"].evidence
    assert by_name["data_completeness"].fraction == Decimal("0.2500")
    assert "funding conditions" in by_name["data_completeness"].evidence
    assert "required documents" in by_name["data_completeness"].evidence


def test_department_and_coverage_mismatches_are_explained() -> None:
    foreign = score_candidate(
        _profile(department="Municipal Administration"),
        _candidate(department="Rural Development", scheme_level="special_purpose_fund"),
    )
    by_name = {component.criterion: component for component in foreign.components}

    assert by_name["department_match"].fraction == Decimal(0)
    assert "Project department is Municipal Administration" in by_name["department_match"].evidence
    assert by_name["coverage_match"].fraction == Decimal("0.6000")
    assert "manual suitability review" in by_name["coverage_match"].evidence


def test_district_fund_coverage_uses_the_recorded_district() -> None:
    scored = score_candidate(_profile(), _candidate(scheme_level="district_fund"))
    coverage = {component.criterion: component for component in scored.components}[
        "coverage_match"
    ]
    assert coverage.fraction == Decimal(1)
    assert "Kanniyakumari" in coverage.evidence


def test_unknown_scheme_level_scores_zero_with_an_explanation() -> None:
    scored = score_candidate(_profile(), _candidate(scheme_level="unrecognised"))
    coverage = {component.criterion: component for component in scored.components}[
        "coverage_match"
    ]
    assert coverage.fraction == Decimal(0)
    assert "not recognised" in coverage.evidence


def test_ranking_is_deterministic_with_a_documented_tie_break() -> None:
    alpha = score_candidate(
        _profile(),
        _candidate(scheme_version_id="version-b", scheme_code="SYN-B", scheme_name="Alpha"),
    )
    beta = score_candidate(
        _profile(),
        _candidate(scheme_version_id="version-a", scheme_code="SYN-A", scheme_name="Beta"),
    )

    ranked = rank_scored([beta, alpha])

    assert [item.candidate.scheme_name for item in ranked] == ["Alpha", "Beta"]
    assert ranked[0].score == ranked[1].score


def test_scored_dictionary_contains_the_breakdown() -> None:
    payload = score_candidate(_profile(), _candidate()).as_dict()

    assert payload["scheme_version_id"] == "version-a"
    assert payload["relevance_score"]
    assert len(payload["score_breakdown"]) == len(WEIGHTS)
