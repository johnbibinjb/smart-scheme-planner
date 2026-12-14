"""Deterministic, explainable relevance scoring for scheme candidates.

The score is a *relevance aid*. It is never an eligibility decision, never an
approval, and every component is traceable to a project or catalogue fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ai.text import compact_list, overlap_terms, tokens

ZERO = Decimal(0)
ONE = Decimal(1)
FOUR_PLACES = Decimal("0.0001")

WEIGHTS: dict[str, Decimal] = {
    "activity_match": Decimal("0.30"),
    "objective_match": Decimal("0.20"),
    "category_match": Decimal("0.15"),
    "department_match": Decimal("0.10"),
    "coverage_match": Decimal("0.10"),
    "data_completeness": Decimal("0.15"),
}


@dataclass(frozen=True)
class ProjectProfile:
    project_id: str
    title: str
    objective_text: str | None
    district: str
    block: str | None
    panchayat: str | None
    department: str | None
    estimated_cost: Decimal | None
    activities: tuple[str, ...]
    objectives: tuple[str, ...]
    fiscal_year: str | None
    assessment_date: date

    @property
    def requirement_text(self) -> str:
        return " ".join(
            part
            for part in (
                self.title,
                self.objective_text or "",
                *self.objectives,
                *self.activities,
            )
            if part
        )


@dataclass(frozen=True)
class CriterionView:
    code: str
    title: str
    description: str
    is_mandatory: bool


@dataclass(frozen=True)
class FundingView:
    component: str
    central_share_pct: Decimal | None = None
    state_share_pct: Decimal | None = None
    beneficiary_share_pct: Decimal | None = None
    max_amount: Decimal | None = None


@dataclass(frozen=True)
class CandidateView:
    scheme_version_id: str
    scheme_code: str
    scheme_name: str
    scheme_version_no: int
    scheme_level: str
    theme: str | None
    department: str | None
    effective_from: date
    effective_to: date | None
    verification_status: str
    is_synthetic: bool
    categories: tuple[str, ...] = ()
    eligibility_criteria: tuple[CriterionView, ...] = ()
    permitted_activities: tuple[str, ...] = ()
    restrictions: tuple[str, ...] = ()
    funding_components: tuple[FundingView, ...] = ()
    required_documents: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScoreComponent:
    criterion: str
    points: Decimal
    max_points: Decimal
    fraction: Decimal
    evidence: str

    def as_dict(self) -> dict[str, str]:
        return {
            "criterion": self.criterion,
            "points": format(self.points, "f"),
            "max_points": format(self.max_points, "f"),
            "fraction": format(self.fraction, "f"),
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class ScoredCandidate:
    candidate: CandidateView
    score: Decimal
    components: tuple[ScoreComponent, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, object]:
        return {
            "scheme_version_id": self.candidate.scheme_version_id,
            "relevance_score": format(self.score, "f"),
            "score_breakdown": [component.as_dict() for component in self.components],
        }


def score_candidate(profile: ProjectProfile, candidate: CandidateView) -> ScoredCandidate:
    """Return a component breakdown whose points add up to the shown score."""

    profile_tokens = tokens(profile.requirement_text)
    activity_tokens = tokens(" ".join(profile.activities) or profile.requirement_text)
    scheme_activity_tokens = tokens(" ".join(candidate.permitted_activities))
    scheme_theme_tokens = tokens(
        " ".join(
            part
            for part in (
                candidate.scheme_name,
                candidate.theme or "",
                *candidate.categories,
            )
            if part
        )
    )

    activity_fraction, activity_evidence = _overlap_fraction(
        activity_tokens,
        scheme_activity_tokens,
        missing_message="No permitted activity is recorded for this scheme version.",
    )
    objective_fraction, objective_evidence = _overlap_fraction(
        profile_tokens,
        scheme_theme_tokens,
        missing_message="The scheme has no theme or category text to compare.",
    )
    category_fraction, category_evidence = _overlap_fraction(
        profile_tokens,
        tokens(" ".join(candidate.categories)),
        missing_message="No scheme category is recorded.",
    )
    department_fraction, department_evidence = _department_match(profile, candidate)
    coverage_fraction, coverage_evidence = _coverage_match(profile, candidate)
    completeness_fraction, completeness_evidence = _data_completeness(candidate)

    fractions = {
        "activity_match": (activity_fraction, activity_evidence),
        "objective_match": (objective_fraction, objective_evidence),
        "category_match": (category_fraction, category_evidence),
        "department_match": (department_fraction, department_evidence),
        "coverage_match": (coverage_fraction, coverage_evidence),
        "data_completeness": (completeness_fraction, completeness_evidence),
    }

    components: list[ScoreComponent] = []
    total = ZERO
    for criterion, weight in WEIGHTS.items():
        fraction, evidence = fractions[criterion]
        points = (weight * fraction).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
        total += points
        components.append(
            ScoreComponent(
                criterion=criterion,
                points=points,
                max_points=weight,
                fraction=fraction,
                evidence=evidence,
            )
        )
    score = min(total.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP), ONE)
    return ScoredCandidate(candidate=candidate, score=score, components=tuple(components))


def rank_scored(candidates: list[ScoredCandidate]) -> list[ScoredCandidate]:
    return sorted(
        candidates,
        key=lambda item: (
            -item.score,
            item.candidate.scheme_name.lower(),
            item.candidate.scheme_version_id,
        ),
    )


def _overlap_fraction(
    wanted: set[str], available: set[str], *, missing_message: str
) -> tuple[Decimal, str]:
    if not available:
        return ZERO, missing_message
    if not wanted:
        return ZERO, "The project has no descriptive text to compare."
    shared = overlap_terms(wanted, available)
    fraction = Decimal(len(shared)) / Decimal(len(wanted))
    fraction = min(fraction, ONE).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
    if shared:
        evidence = "Matched terms: " + ", ".join(compact_list(shared, limit=8))
    else:
        evidence = "No descriptive term matched the scheme data."
    return fraction, evidence


def _department_match(profile: ProjectProfile, candidate: CandidateView) -> tuple[Decimal, str]:
    if not profile.department or not candidate.department:
        return ZERO, "Department data is not recorded on both sides."
    if profile.department.strip().lower() == candidate.department.strip().lower():
        return ONE, f"Project and scheme both belong to {profile.department}."
    return ZERO, (
        f"Project department is {profile.department}; scheme department is "
        f"{candidate.department}."
    )


def _coverage_match(profile: ProjectProfile, candidate: CandidateView) -> tuple[Decimal, str]:
    level = (candidate.scheme_level or "").strip().lower()
    if level in {"central", "state"}:
        return ONE, f"The scheme level ({level}) applies to Tamil Nadu projects."
    if level == "district_fund":
        if profile.district:
            return ONE, f"The district fund can be considered for {profile.district}."
        return Decimal("0.5000"), "The project has no district recorded."
    if level == "special_purpose_fund":
        return Decimal("0.6000"), "A special-purpose fund requires manual suitability review."
    return ZERO, "The scheme level is not recognised."


def _data_completeness(candidate: CandidateView) -> tuple[Decimal, str]:
    groups = {
        "eligibility criteria": bool(candidate.eligibility_criteria),
        "permitted activities": bool(candidate.permitted_activities),
        "funding conditions": bool(candidate.funding_components),
        "required documents": bool(candidate.required_documents),
    }
    present = sum(1 for value in groups.values() if value)
    fraction = (Decimal(present) / Decimal(len(groups))).quantize(
        FOUR_PLACES, rounding=ROUND_HALF_UP
    )
    missing = [name for name, value in groups.items() if not value]
    evidence = (
        "Catalogue data present for all scored groups."
        if not missing
        else "Catalogue data is missing: " + ", ".join(missing) + "."
    )
    return fraction, evidence


__all__ = [
    "WEIGHTS",
    "CandidateView",
    "CriterionView",
    "FundingView",
    "ProjectProfile",
    "ScoreComponent",
    "ScoredCandidate",
    "rank_scored",
    "score_candidate",
]
