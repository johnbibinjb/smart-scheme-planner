"""Engine A: deterministic planning scoring, convergence and roadmap assembly."""

from ai.scheme_planning.convergence import (
    INSUFFICIENT_EVIDENCE,
    PERMITTED,
    PROHIBITED,
    RESTRICTED,
    ConvergenceDecision,
    ConvergenceRuleView,
    assess_convergence,
)
from ai.scheme_planning.roadmap import (
    DocumentRequirementView,
    RoadmapDraft,
    RoadmapStageDraft,
    SchemeRoadmapInput,
    StageView,
    build_roadmap,
)
from ai.scheme_planning.scoring import (
    WEIGHTS,
    CandidateView,
    CriterionView,
    FundingView,
    ProjectProfile,
    ScoreComponent,
    ScoredCandidate,
    rank_scored,
    score_candidate,
)

__all__ = [
    "INSUFFICIENT_EVIDENCE",
    "PERMITTED",
    "PROHIBITED",
    "RESTRICTED",
    "WEIGHTS",
    "CandidateView",
    "ConvergenceDecision",
    "ConvergenceRuleView",
    "CriterionView",
    "DocumentRequirementView",
    "FundingView",
    "ProjectProfile",
    "RoadmapDraft",
    "RoadmapStageDraft",
    "SchemeRoadmapInput",
    "ScoreComponent",
    "ScoredCandidate",
    "StageView",
    "assess_convergence",
    "build_roadmap",
    "rank_scored",
    "score_candidate",
]
