"""Scheme Planning Engine (Engine A) application service.

Deterministic scoring, convergence and roadmap assembly live in ``ai``. This
service binds them to persisted catalogue records, project scope, retrieval
citations and audit events. Gemini may summarise requirements; it never changes
a score, a convergence outcome or a roadmap stage.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from ai.errors import AIError
from ai.prompts.templates import (
    PROMPT_VERSION,
    detect_injection_patterns,
    render_requirement_prompt,
)
from ai.scheme_planning.convergence import (
    INSUFFICIENT_EVIDENCE as CONVERGENCE_INSUFFICIENT,
)
from ai.scheme_planning.convergence import (
    PERMITTED,
    PROHIBITED,
    RESTRICTED,
    ConvergenceRuleView,
    assess_convergence,
)
from ai.scheme_planning.roadmap import (
    DocumentRequirementView,
    SchemeRoadmapInput,
    StageView,
    build_roadmap,
)
from ai.scheme_planning.scoring import (
    CandidateView,
    CriterionView,
    FundingView,
    ProjectProfile,
    ScoredCandidate,
    rank_scored,
    score_candidate,
)
from ai.text import compact_list, tokens
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, UnprocessableEntity
from app.database.session import evaluator_write_context
from app.models.catalogue import GuidelineClause, SchemeVersion
from app.models.enums import (
    ConvergenceOutcome,
    RunStatus,
    VerificationStatus,
)
from app.models.planning import (
    Comparison,
    ComparisonItem,
    ConvergenceAssessment,
    PlanningRun,
    Recommendation,
    RecommendationCitation,
    Roadmap,
    RoadmapStage,
)
from app.repositories.audit import AuditRepository
from app.repositories.engine import EngineRepository
from app.rules.evaluator import RuleStatus, evaluate_rule
from app.schemas.planning import (
    AnalysisResponse,
    CitationResponse,
    ComparisonItemResponse,
    ComparisonResponse,
    ConvergenceResponse,
    ProjectProfileResponse,
    RecommendationResponse,
    RecommendResponse,
    RoadmapResponse,
    RoadmapStageResponse,
    ScoreComponentResponse,
)
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime
from app.services.engine_support import (
    assessment_day,
    build_profile,
    build_rule_inputs,
    citation_from_clause,
    citation_from_retrieval,
    citation_snapshot,
    load_project,
    present_evidence_codes,
    project_documents,
    project_facts,
    unconfirmed_fact_keys,
)

RELEVANCE_NOTE = (
    "The relevance score is a planning aid based on recorded project and "
    "catalogue data. It is not an eligibility determination or an approval."
)
ALLOWED_ROADMAP_STAGES = {
    "concept",
    "survey",
    "dpr",
    "approval",
    "application",
    "funding",
    "implementation",
}
STAGE_ALIASES = {
    "document": "application",
    "documents": "application",
    "documentation": "application",
    "review": "approval",
    "sanction": "approval",
    "sanctioned": "approval",
    "tender": "implementation",
    "procurement": "implementation",
    "construction": "implementation",
    "estimate": "dpr",
    "planning": "concept",
    "disbursement": "funding",
}


class RequirementPayload(BaseModel):
    objective_summary: str = Field(min_length=3, max_length=2_000)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    limitations: list[str] = Field(default_factory=list, max_length=20)


@dataclass(frozen=True)
class _Analysis:
    objective_summary: str
    keywords: tuple[str, ...]
    constraints: tuple[str, ...]
    missing_inputs: tuple[str, ...]
    limitations: tuple[str, ...]
    model_provider: str | None
    model_name: str | None
    prompt_version: str | None


class PlanningService:
    def __init__(
        self,
        session: Session,
        runtime: AIRuntime | None,
        *,
        allow_synthetic: bool,
    ) -> None:
        self.session = session
        self.runtime = runtime
        self.allow_synthetic = allow_synthetic
        self.repository = EngineRepository(session)
        self.audit = AuditRepository(session)

    # ------------------------------------------------------------------
    # Requirement analysis
    # ------------------------------------------------------------------
    def analyze(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        description: str | None,
        assessment_date: date | None,
        request_id: str | None = None,
    ) -> AnalysisResponse:
        project = load_project(self.session, principal, project_id)
        on_date = assessment_day(assessment_date)
        profile = build_profile(project, on_date)
        facts = project_facts(self.session, project_id)
        analysis = self._analyse(project, profile, description, facts)

        now = datetime.now(UTC)
        run = PlanningRun(
            project_id=project.id,
            status=RunStatus.COMPLETED,
            objective_summary=analysis.objective_summary,
            model_provider=analysis.model_provider,
            model_name=analysis.model_name,
            prompt_version=analysis.prompt_version,
            retrieval_snapshot=[],
            initiated_by=principal.user_id,
            started_at=now,
            completed_at=now,
        )
        with evaluator_write_context(self.session):
            self.session.add(run)
            self.session.flush()
        self.audit.record(
            action="planning.analyzed",
            actor_user_id=principal.user_id,
            entity_type="planning_run",
            entity_id=run.id,
            after={"project_id": str(project.id), "assessment_date": on_date.isoformat()},
            request_id=request_id,
        )
        return AnalysisResponse(
            run_id=run.id,
            project_id=project.id,
            objective_summary=analysis.objective_summary,
            keywords=list(analysis.keywords),
            constraints=list(analysis.constraints),
            profile=_profile_response(profile),
            missing_inputs=list(analysis.missing_inputs),
            limitations=list(analysis.limitations),
            model_provider=analysis.model_provider,
            model_name=analysis.model_name,
            prompt_version=analysis.prompt_version,
        )

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------
    def recommend(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        limit: int,
        assessment_date: date | None,
        request_id: str | None = None,
    ) -> RecommendResponse:
        project = load_project(self.session, principal, project_id)
        on_date = assessment_day(assessment_date)
        profile = build_profile(project, on_date)
        facts = project_facts(self.session, project_id)
        documents = project_documents(self.session, project_id)
        evidence_codes = present_evidence_codes(documents)
        inputs = build_rule_inputs(project, facts)
        analysis = self._analyse(project, profile, None, facts)

        versions = self.repository.list_verified_versions(on_date=on_date, limit=100)
        scored: list[ScoredCandidate] = []
        exclusions: dict[str, str] = {}
        candidate_by_id: dict[str, SchemeVersion] = {}
        limitations = list(analysis.limitations)

        retrieval_warnings: list[str] = []
        retrieval = self.runtime.retrieval_service() if self.runtime else None
        if retrieval is None:
            retrieval_warnings.append(
                "Guideline retrieval is unavailable, so recommendations carry no "
                "passage citations. Configure the embedding model and vector store "
                "before relying on citation coverage."
            )

        for version in versions:
            candidate = _candidate_view(version)
            candidate_by_id[candidate.scheme_version_id] = version
            exclusion = self._mandatory_exclusion(
                version, inputs=inputs, evidence_codes=evidence_codes, on_date=on_date
            )
            if exclusion is not None:
                exclusions[candidate.scheme_version_id] = exclusion
            scored.append(score_candidate(profile, candidate))

        ranked = rank_scored(scored)
        ranked.sort(
            key=lambda item: (
                item.candidate.scheme_version_id in exclusions,
                -item.score,
                item.candidate.scheme_name.lower(),
                item.candidate.scheme_version_id,
            )
        )
        ranked = ranked[: max(1, limit)]

        citations_by_version: dict[str, list[CitationResponse]] = {}
        citation_rows: list[dict[str, Any]] = []
        if retrieval is not None:
            for item in ranked:
                if item.candidate.scheme_version_id in exclusions:
                    continue
                try:
                    result = retrieval.search(
                        profile.requirement_text,
                        scheme_version_ids=[item.candidate.scheme_version_id],
                        on_date=on_date,
                        top_k=3,
                        allow_synthetic=self.allow_synthetic,
                    )
                except AIError:
                    retrieval_warnings.append(
                        "Guideline retrieval failed for at least one candidate. Its "
                        "recommendation carries no passage citations."
                    )
                    continue
                retrieval_warnings.extend(
                    warning
                    for warning in result.warnings
                    if warning not in retrieval_warnings
                )
                citations = [citation_from_retrieval(citation) for citation in result.citations]
                citations_by_version[item.candidate.scheme_version_id] = citations
                citation_rows.extend(citation_snapshot(citation) for citation in citations)

        # A vector index can outlive the guideline rows it was built from (for
        # example after a document is removed or directly re-provisioned). Never
        # persist a citation that no longer resolves to a stored clause.
        stale_citations = 0
        cited_clause_ids = {
            uuid.UUID(citation.clause_id)
            for citations in citations_by_version.values()
            for citation in citations
            if citation.clause_id
        }
        if cited_clause_ids:
            stored_clause_ids = set(
                self.session.scalars(
                    select(GuidelineClause.id).where(
                        GuidelineClause.id.in_(cited_clause_ids)
                    )
                )
            )
            for version_id, citations in list(citations_by_version.items()):
                kept = [
                    citation
                    for citation in citations
                    if not citation.clause_id
                    or uuid.UUID(citation.clause_id) in stored_clause_ids
                ]
                stale_citations += len(citations) - len(kept)
                citations_by_version[version_id] = kept
        if stale_citations:
            retrieval_warnings.append(
                f"{stale_citations} retrieved citation(s) referenced guideline clauses "
                "that are no longer stored and were excluded. Re-index the current "
                "verified guideline versions."
            )
            citation_rows = [
                citation_snapshot(citation)
                for citations in citations_by_version.values()
                for citation in citations
            ]

        now = datetime.now(UTC)
        run = PlanningRun(
            project_id=project.id,
            status=RunStatus.COMPLETED,
            objective_summary=analysis.objective_summary,
            model_provider=analysis.model_provider,
            model_name=analysis.model_name,
            prompt_version=analysis.prompt_version,
            retrieval_snapshot=citation_rows,
            initiated_by=principal.user_id,
            started_at=now,
            completed_at=now,
        )

        recommendations: list[Recommendation] = []
        with evaluator_write_context(self.session):
            self.session.add(run)
            self.session.flush()
            for rank, item in enumerate(ranked, start=1):
                version = candidate_by_id[item.candidate.scheme_version_id]
                exclusion_reason = exclusions.get(item.candidate.scheme_version_id)
                recommendation = Recommendation(
                    planning_run_id=run.id,
                    scheme_version_id=version.id,
                    rank=rank,
                    relevance_score=item.score,
                    score_breakdown=[component.as_dict() for component in item.components],
                    excluded=exclusion_reason is not None,
                    exclusion_reason=exclusion_reason,
                    explanation=_recommendation_explanation(item, exclusion_reason),
                )
                self.session.add(recommendation)
                recommendations.append(recommendation)
            self.session.flush()

            for recommendation in recommendations:
                if recommendation.excluded:
                    continue
                for citation in citations_by_version.get(
                    str(recommendation.scheme_version_id), []
                ):
                    if not citation.clause_id:
                        continue
                    self.session.add(
                        RecommendationCitation(
                            recommendation_id=recommendation.id,
                            clause_id=uuid.UUID(citation.clause_id),
                            relevance=_clamp_score(0.5),
                        )
                    )
            # Flush inside the evaluator context: rows still pending when the
            # context is restored would be written under the request context and
            # rejected by RLS.
            self.session.flush()
        self.audit.record(
            action="planning.recommended",
            actor_user_id=principal.user_id,
            entity_type="planning_run",
            entity_id=run.id,
            after={
                "project_id": str(project.id),
                "recommendations": len(recommendations),
                "excluded": len(exclusions),
            },
            request_id=request_id,
        )

        if not versions:
            limitations.append(
                "No verified, effective scheme version is recorded on the assessment "
                "date, so no candidate could be ranked."
            )
        if not ranked:
            limitations.append("No candidate scheme could be scored from current data.")
        if exclusions:
            limitations.append(
                "Candidate schemes were excluded only where a verified mandatory rule "
                "produced a deterministic FAIL. PENDING rules do not exclude a scheme."
            )
        limitations.append(RELEVANCE_NOTE)
        for key in unconfirmed_fact_keys(facts):
            limitations.append(
                f"Extracted fact '{key}' has not been confirmed by an officer and was "
                "not used where review is required."
            )

        return RecommendResponse(
            run_id=run.id,
            status=run.status,
            analysis=AnalysisResponse(
                run_id=run.id,
                project_id=project.id,
                objective_summary=analysis.objective_summary,
                keywords=list(analysis.keywords),
                constraints=list(analysis.constraints),
                profile=_profile_response(profile),
                missing_inputs=list(analysis.missing_inputs),
                limitations=list(analysis.limitations),
                model_provider=analysis.model_provider,
                model_name=analysis.model_name,
                prompt_version=analysis.prompt_version,
            ),
            recommendations=[
                _recommendation_response(recommendation, candidate_by_id)
                for recommendation in recommendations
            ],
            limitations=_unique(limitations),
            retrieval_warnings=_unique(retrieval_warnings),
            model_provider=analysis.model_provider,
            model_name=analysis.model_name,
            prompt_version=analysis.prompt_version,
        )

    # ------------------------------------------------------------------
    # Comparison
    # ------------------------------------------------------------------
    def compare(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        scheme_version_ids: list[uuid.UUID],
        request_id: str | None = None,
    ) -> ComparisonResponse:
        project = load_project(self.session, principal, project_id)
        versions = self._verified_versions(scheme_version_ids)
        limitations = [
            (
                "Comparison rows reproduce recorded catalogue values; they are not an "
                "approval, ranking or eligibility determination."
            ),
        ]
        items: list[ComparisonItemResponse] = []
        missing_any = False
        for version in versions:
            criteria, missing = _comparison_criteria(version)
            missing_any = missing_any or bool(missing)
            items.append(
                ComparisonItemResponse(
                    scheme_id=version.scheme_id,
                    scheme_version_id=version.id,
                    scheme_code=version.scheme.code,
                    scheme_name=version.scheme.name,
                    scheme_version_no=version.version_no,
                    verification_status=version.verification_status,
                    effective_from=version.effective_from,
                    effective_to=version.effective_to,
                    is_synthetic=version.is_synthetic,
                    criteria=criteria,
                    missing_data=missing,
                )
            )
        if missing_any:
            limitations.append(
                "Some catalogue groups are empty. A blank group means the data is not "
                "recorded, not that the requirement does not exist."
            )

        comparison = Comparison(
            project_id=project.id,
            name=f"Comparison for {project.code}",
            created_by=principal.user_id,
        )
        self.session.add(comparison)
        self.session.flush()
        for version in versions:
            self.session.add(
                ComparisonItem(comparison_id=comparison.id, scheme_version_id=version.id)
            )
        self.session.flush()

        self.audit.record(
            action="planning.compared",
            actor_user_id=principal.user_id,
            entity_type="comparison",
            entity_id=comparison.id,
            after={
                "project_id": str(project.id),
                "scheme_version_ids": [str(version.id) for version in versions],
            },
            request_id=request_id,
        )
        return ComparisonResponse(
            comparison_id=comparison.id,
            project_id=project.id,
            name=comparison.name,
            created_at=comparison.created_at,
            items=items,
            limitations=limitations,
        )

    # ------------------------------------------------------------------
    # Convergence
    # ------------------------------------------------------------------
    def convergence(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        scheme_version_ids: list[uuid.UUID],
        combined_funding_pct: float | None,
        conditions_confirmed: bool | None,
        request_id: str | None = None,
    ) -> ConvergenceResponse:
        project = load_project(self.session, principal, project_id)
        if len(set(scheme_version_ids)) != 2:
            raise UnprocessableEntity("Exactly two different scheme versions are required")
        versions = sorted(
            self._verified_versions(scheme_version_ids), key=lambda item: str(item.id)
        )
        version_a, version_b = versions

        rules = self.repository.convergence_rules(
            version_a=version_a.id, version_b=version_b.id
        )
        rule_views = [
            ConvergenceRuleView(
                rule_id=str(rule.id),
                outcome=rule.outcome.value,
                verification_status=rule.verification_status.value,
                conditions_text=rule.conditions_text,
                max_combined_pct=rule.max_combined_pct,
                clause_id=str(rule.clause_id),
                clause_no=rule.clause.clause_no if rule.clause else None,
                document_title=(
                    rule.clause.guideline_document.title if rule.clause else None
                ),
                page_from=rule.clause.page_from if rule.clause else None,
                source_url=(
                    rule.clause.guideline_document.source_record.url
                    if rule.clause and rule.clause.guideline_document.source_record
                    else None
                ),
                is_synthetic=(
                    rule.clause.guideline_document.is_synthetic if rule.clause else False
                ),
            )
            for rule in rules
        ]
        decision = assess_convergence(
            rule_views,
            combined_funding_pct=(
                Decimal(str(combined_funding_pct))
                if combined_funding_pct is not None
                else None
            ),
            conditions_confirmed=conditions_confirmed,
        )
        matched_rule = next(
            (rule for rule in rules if str(rule.id) == decision.rule_id), None
        )
        citation = (
            citation_from_clause(matched_rule.clause if matched_rule else None)
        )

        assessment = ConvergenceAssessment(
            project_id=project.id,
            scheme_version_a_id=version_a.id,
            scheme_version_b_id=version_b.id,
            outcome=ConvergenceOutcome(decision.outcome),
            convergence_rule_id=matched_rule.id if matched_rule else None,
            rationale=decision.rationale,
        )
        with evaluator_write_context(self.session):
            self.session.add(assessment)
            self.session.flush()

        self.audit.record(
            action="planning.convergence_assessed",
            actor_user_id=principal.user_id,
            entity_type="convergence_assessment",
            entity_id=assessment.id,
            after={
                "project_id": str(project.id),
                "outcome": decision.outcome,
                "rule_id": decision.rule_id,
            },
            request_id=request_id,
        )
        limitations: list[str] = []
        if decision.outcome == CONVERGENCE_INSUFFICIENT:
            limitations.append(
                "No verified rule supports a convergence decision for this pair."
            )
        if decision.outcome != PERMITTED:
            limitations.append(
                "The pair must not be treated as approved for combined funding without "
                "officer review."
            )
        return ConvergenceResponse(
            assessment_id=assessment.id,
            project_id=project.id,
            scheme_version_a_id=version_a.id,
            scheme_version_b_id=version_b.id,
            scheme_code_a=version_a.scheme.code,
            scheme_name_a=version_a.scheme.name,
            scheme_code_b=version_b.scheme.code,
            scheme_name_b=version_b.scheme.name,
            outcome=assessment.outcome,
            rationale=decision.rationale,
            conditions_text=decision.conditions_text,
            max_combined_pct=(
                float(decision.max_combined_pct)
                if decision.max_combined_pct is not None
                else None
            ),
            convergence_rule_id=assessment.convergence_rule_id,
            citation=citation,
            limitations=limitations,
            review_required=decision.outcome != PERMITTED,
        )

    # ------------------------------------------------------------------
    # Roadmap
    # ------------------------------------------------------------------
    def roadmap(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        scheme_version_ids: list[uuid.UUID],
        request_id: str | None = None,
    ) -> RoadmapResponse:
        project = load_project(self.session, principal, project_id)
        if len(set(scheme_version_ids)) != len(scheme_version_ids):
            raise UnprocessableEntity("Duplicate scheme versions are not permitted")
        versions = self._verified_versions(scheme_version_ids)
        limitations: list[str] = []
        prohibited_pairs: list[tuple[str, str]] = []
        for left, right in _pairs(versions):
            rules = self.repository.convergence_rules(
                version_a=left.id, version_b=right.id
            )
            decision = assess_convergence(
                [
                    ConvergenceRuleView(
                        rule_id=str(rule.id),
                        outcome=rule.outcome.value,
                        verification_status=rule.verification_status.value,
                        conditions_text=rule.conditions_text,
                        max_combined_pct=rule.max_combined_pct,
                        clause_id=str(rule.clause_id),
                    )
                    for rule in rules
                ]
            )
            if decision.outcome == PROHIBITED:
                prohibited_pairs.append((left.scheme.code, right.scheme.code))
            elif decision.outcome == RESTRICTED:
                limitations.append(
                    f"Convergence between {left.scheme.code} and {right.scheme.code} "
                    f"is restricted: {decision.rationale}"
                )
            elif decision.outcome == CONVERGENCE_INSUFFICIENT:
                limitations.append(
                    f"Convergence between {left.scheme.code} and {right.scheme.code} "
                    "has insufficient evidence; the roadmap does not assert it."
                )

        selections: list[SchemeRoadmapInput] = []
        for version in versions:
            stages = tuple(
                StageView(
                    stage=self._normalise_stage(stage.stage),
                    sequence=stage.sequence,
                    title=stage.title,
                    typical_days=stage.typical_days,
                    authority_id=str(stage.authority_id) if stage.authority_id else None,
                    authority_name=stage.authority.name if stage.authority else None,
                    clause_id=str(stage.clause_id) if stage.clause_id else None,
                )
                for stage in sorted(
                    version.timeline_stages, key=lambda row: (row.stage, row.sequence)
                )
            )
            documents = tuple(
                DocumentRequirementView(
                    document_code=document.document_code,
                    name=document.name,
                    is_mandatory=document.is_mandatory,
                    stage=self._normalise_stage(document.stage),
                    authority_id=(
                        str(document.issuer_authority_id)
                        if document.issuer_authority_id
                        else None
                    ),
                    issuer_authority=(
                        document.issuer_authority.name
                        if document.issuer_authority
                        else None
                    ),
                    clause_id=str(document.clause_id) if document.clause_id else None,
                )
                for document in version.required_documents
            )
            selections.append(
                SchemeRoadmapInput(
                    scheme_version_id=str(version.id),
                    scheme_code=version.scheme.code,
                    scheme_name=version.scheme.name,
                    stages=stages,
                    documents=documents,
                )
            )

        draft = build_roadmap(selections, prohibited_pairs=prohibited_pairs)
        limitations = _unique([*limitations, *draft.limitations])
        blocked = draft.blocked or any(stage.status == "blocked" for stage in draft.stages)
        if blocked:
            limitations.append(
                "A verified rule prohibits combining the selected schemes. The draft "
                "roadmap is blocked and must not be treated as an approved plan."
            )

        roadmap = Roadmap(
            project_id=project.id,
            version=self.repository.next_roadmap_version(project.id),
            status="draft",
            created_by=principal.user_id,
        )
        stages: list[RoadmapStage] = []
        with evaluator_write_context(self.session):
            self.session.add(roadmap)
            self.session.flush()
            previous: RoadmapStage | None = None
            for stage in draft.stages:
                row = RoadmapStage(
                    roadmap_id=roadmap.id,
                    sequence=stage.sequence,
                    stage=stage.stage,
                    title=stage.title,
                    description=stage.description,
                    authority_id=_uuid_or_none(stage.authority_id),
                    clause_id=_uuid_or_none(stage.clause_id),
                    depends_on_stage_id=previous.id if previous else None,
                    target_days=stage.target_days,
                    status=stage.status,
                )
                self.session.add(row)
                self.session.flush()
                stages.append(row)
                previous = row
        self.audit.record(
            action="planning.roadmap_created",
            actor_user_id=principal.user_id,
            entity_type="roadmap",
            entity_id=roadmap.id,
            after={
                "project_id": str(project.id),
                "version": roadmap.version,
                "stages": len(stages),
                "blocked": blocked,
            },
            request_id=request_id,
        )
        return RoadmapResponse(
            roadmap_id=roadmap.id,
            project_id=project.id,
            version=roadmap.version,
            status=roadmap.status,
            blocked=blocked,
            created_at=roadmap.created_at,
            stages=[
                RoadmapStageResponse(
                    id=row.id,
                    sequence=row.sequence,
                    stage=row.stage,
                    title=row.title,
                    description=row.description,
                    authority_name=(
                        next(
                            (
                                stage.authority_name
                                for stage in draft.stages
                                if stage.sequence == row.sequence
                            ),
                            None,
                        )
                    ),
                    clause_id=row.clause_id,
                    target_days=row.target_days,
                    status=row.status,
                    depends_on_stage_id=row.depends_on_stage_id,
                )
                for row in stages
            ],
            limitations=limitations,
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _analyse(
        self,
        project,
        profile: ProjectProfile,
        description: str | None,
        facts,
    ) -> _Analysis:
        missing: list[str] = []
        constraints: list[str] = []
        limitations: list[str] = []

        if not profile.activities:
            missing.append("activities")
            constraints.append(
                "No structured project activity is recorded, so activity alignment "
                "cannot be verified."
            )
        if not profile.objectives and not profile.objective_text:
            missing.append("objectives")
            constraints.append("No project objective is recorded.")
        if profile.estimated_cost is None:
            missing.append("estimated_cost")
            constraints.append(
                "No estimated project cost is recorded, so funding conditions cannot "
                "be assessed in planning."
            )
        if not profile.fiscal_year:
            constraints.append("No fiscal year is recorded.")

        keywords = sorted(tokens(profile.requirement_text))[:12]
        fallback_summary = _fallback_summary(profile)
        limitations.append(
            "The requirement summary is advisory and must not be read as an "
            "eligibility decision."
        )
        if description:
            injection = detect_injection_patterns(description)
            if injection:
                limitations.append(
                    "The officer description contains instruction-like text; it was "
                    "treated as untrusted data."
                )

        gemini = self.runtime.gemini if self.runtime else None
        if gemini is None or not gemini.available:
            limitations.append(
                "No Gemini key is configured; the requirement summary and keywords "
                "were produced deterministically from recorded project data."
            )
            return _Analysis(
                objective_summary=fallback_summary,
                keywords=tuple(keywords),
                constraints=tuple(constraints),
                missing_inputs=tuple(missing),
                limitations=tuple(_unique(limitations)),
                model_provider=None,
                model_name=None,
                prompt_version=PROMPT_VERSION,
            )

        project_payload = {
            "code": project.code,
            "title": project.title,
            "objective_text": project.objective_text,
            "district": profile.district,
            "block": profile.block,
            "panchayat": profile.panchayat,
            "department": profile.department,
            "estimated_cost": str(profile.estimated_cost) if profile.estimated_cost else None,
            "fiscal_year": profile.fiscal_year,
            "objectives": list(profile.objectives),
            "activities": list(profile.activities),
            "unconfirmed_fact_keys": unconfirmed_fact_keys(facts),
        }
        try:
            system, user = render_requirement_prompt(
                project=project_payload, description=description
            )
            payload = RequirementPayload.model_validate(
                gemini.generate_json(system_prompt=system, user_prompt=user)
            )
        except (AIError, ValidationError, ValueError):
            limitations.append(
                "The requirement model was unavailable or returned invalid output; "
                "the deterministic summary is shown instead."
            )
            return _Analysis(
                objective_summary=fallback_summary,
                keywords=tuple(keywords),
                constraints=tuple(constraints),
                missing_inputs=tuple(missing),
                limitations=tuple(_unique(limitations)),
                model_provider=None,
                model_name=None,
                prompt_version=PROMPT_VERSION,
            )

        limitations.extend(payload.limitations)
        return _Analysis(
            objective_summary=payload.objective_summary,
            keywords=tuple(compact_list(payload.keywords, limit=20) or keywords),
            constraints=tuple(
                _unique([*constraints, *compact_list(payload.constraints, limit=20)])
            ),
            missing_inputs=tuple(missing),
            limitations=tuple(_unique(limitations)),
            model_provider="gemini",
            model_name=gemini.model_name,
            prompt_version=PROMPT_VERSION,
        )

    def _verified_versions(self, ids: list[uuid.UUID]) -> list[SchemeVersion]:
        versions: list[SchemeVersion] = []
        for version_id in ids:
            version = self.repository.get_version(version_id)
            if version is None or version.verification_status != VerificationStatus.VERIFIED:
                raise NotFound(
                    "A verified scheme version was not found for one of the supplied IDs"
                )
            versions.append(version)
        return versions

    def _mandatory_exclusion(
        self,
        version: SchemeVersion,
        *,
        inputs: dict[str, Any],
        evidence_codes: set[str],
        on_date: date,
    ) -> str | None:
        """Exclude only on a deterministic FAIL from a verified mandatory rule."""

        for criterion in version.eligibility_criteria:
            rule = criterion.rule
            if not criterion.is_mandatory or rule is None:
                continue
            if rule.verification_status != VerificationStatus.VERIFIED:
                continue
            rule_set = rule.rule_set
            if rule_set.verification_status != VerificationStatus.VERIFIED:
                continue
            if rule_set.effective_from > on_date:
                continue
            if rule_set.effective_to is not None and rule_set.effective_to <= on_date:
                continue
            outcome = evaluate_rule(
                required_inputs=rule.required_inputs,
                expression=rule.expression,
                expected_evidence=rule.expected_evidence,
                inputs=inputs,
                evidence_present=sorted(evidence_codes),
            )
            if outcome.status == RuleStatus.FAIL:
                return (
                    f"Mandatory eligibility rule {rule.rule_code} recorded FAIL: "
                    f"{outcome.reason}"
                )
        return None

    @staticmethod
    def _normalise_stage(value: str | None) -> str:
        cleaned = (value or "").strip().lower().replace(" ", "_")
        if cleaned in ALLOWED_ROADMAP_STAGES:
            return cleaned
        return STAGE_ALIASES.get(cleaned, "application")


def _profile_response(profile: ProjectProfile) -> ProjectProfileResponse:
    return ProjectProfileResponse(
        project_id=uuid.UUID(profile.project_id),
        title=profile.title,
        objective_text=profile.objective_text,
        district=profile.district,
        block=profile.block,
        panchayat=profile.panchayat,
        department=profile.department,
        estimated_cost=(
            float(profile.estimated_cost) if profile.estimated_cost is not None else None
        ),
        activities=list(profile.activities),
        objectives=list(profile.objectives),
        fiscal_year=profile.fiscal_year,
        assessment_date=profile.assessment_date,
    )


def _candidate_view(version: SchemeVersion) -> CandidateView:
    scheme = version.scheme
    return CandidateView(
        scheme_version_id=str(version.id),
        scheme_code=scheme.code,
        scheme_name=scheme.name,
        scheme_version_no=version.version_no,
        scheme_level=scheme.scheme_level.value,
        theme=scheme.theme,
        department=(
            scheme.sponsoring_department.name if scheme.sponsoring_department else None
        ),
        effective_from=version.effective_from,
        effective_to=version.effective_to,
        verification_status=version.verification_status.value,
        is_synthetic=version.is_synthetic,
        categories=tuple(link.category.name for link in scheme.category_links if link.category),
        eligibility_criteria=tuple(
            CriterionView(
                code=criterion.criterion_code,
                title=criterion.title,
                description=criterion.description,
                is_mandatory=criterion.is_mandatory,
            )
            for criterion in version.eligibility_criteria
        ),
        permitted_activities=tuple(
            item.description for item in version.permitted_activities
        ),
        restrictions=tuple(
            f"{item.restriction_code}: {item.description}" for item in version.restrictions
        ),
        funding_components=tuple(
            FundingView(
                component=item.component,
                central_share_pct=item.central_share_pct,
                state_share_pct=item.state_share_pct,
                beneficiary_share_pct=item.beneficiary_share_pct,
                max_amount=item.max_amount,
            )
            for item in version.funding_conditions
        ),
        required_documents=tuple(item.name for item in version.required_documents),
    )


def _comparison_criteria(version: SchemeVersion) -> tuple[dict[str, Any], list[str]]:
    scheme = version.scheme
    criteria: dict[str, Any] = {
        "scheme_level": scheme.scheme_level.value,
        "theme": scheme.theme,
        "department": (
            scheme.sponsoring_department.name if scheme.sponsoring_department else None
        ),
        "categories": [
            link.category.name for link in scheme.category_links if link.category
        ],
        "eligibility_criteria": [
            {
                "code": criterion.criterion_code,
                "title": criterion.title,
                "description": criterion.description,
                "is_mandatory": criterion.is_mandatory,
                "clause_id": str(criterion.clause_id) if criterion.clause_id else None,
                "rule_id": str(criterion.rule_id) if criterion.rule_id else None,
            }
            for criterion in version.eligibility_criteria
        ],
        "permitted_activities": [
            {
                "code": item.activity_code,
                "description": item.description,
                "max_funding_share_pct": item.max_funding_share_pct,
                "clause_id": str(item.clause_id) if item.clause_id else None,
            }
            for item in version.permitted_activities
        ],
        "restrictions": [
            {
                "code": item.restriction_code,
                "description": item.description,
                "severity": item.severity,
                "clause_id": str(item.clause_id) if item.clause_id else None,
            }
            for item in version.restrictions
        ],
        "funding_conditions": [
            {
                "component": item.component,
                "funding_pattern": item.funding_pattern,
                "central_share_pct": item.central_share_pct,
                "state_share_pct": item.state_share_pct,
                "beneficiary_share_pct": item.beneficiary_share_pct,
                "max_amount": item.max_amount,
                "unit_basis": item.unit_basis,
                "clause_id": str(item.clause_id) if item.clause_id else None,
            }
            for item in version.funding_conditions
        ],
        "required_documents": [
            {
                "code": item.document_code,
                "name": item.name,
                "is_mandatory": item.is_mandatory,
                "stage": item.stage,
                "issuer_authority": (
                    item.issuer_authority.name if item.issuer_authority else None
                ),
                "clause_id": str(item.clause_id) if item.clause_id else None,
            }
            for item in version.required_documents
        ],
        "timeline_stages": [
            {
                "stage": item.stage,
                "sequence": item.sequence,
                "title": item.title,
                "typical_days": item.typical_days,
                "authority": item.authority.name if item.authority else None,
                "clause_id": str(item.clause_id) if item.clause_id else None,
            }
            for item in version.timeline_stages
        ],
    }
    groups = {
        "eligibility criteria": criteria["eligibility_criteria"],
        "permitted activities": criteria["permitted_activities"],
        "restrictions": criteria["restrictions"],
        "funding conditions": criteria["funding_conditions"],
        "required documents": criteria["required_documents"],
        "timeline stages": criteria["timeline_stages"],
        "categories": criteria["categories"],
    }
    return criteria, [name for name, value in groups.items() if not value]


def _recommendation_response(
    recommendation: Recommendation, versions: dict[str, SchemeVersion]
) -> RecommendationResponse:
    version = versions[str(recommendation.scheme_version_id)]
    citations: list[CitationResponse] = []
    for citation in recommendation.citations:
        response = citation_from_clause(citation.clause)
        if response is not None:
            citations.append(response)
    return RecommendationResponse(
        id=recommendation.id,
        run_id=recommendation.planning_run_id,
        scheme_id=version.scheme_id,
        scheme_version_id=recommendation.scheme_version_id,
        scheme_code=version.scheme.code,
        scheme_name=version.scheme.name,
        scheme_version_no=version.version_no,
        rank=recommendation.rank,
        relevance_score=float(recommendation.relevance_score),
        score_breakdown=[
            ScoreComponentResponse(
                criterion=str(component.get("criterion")),
                points=float(component.get("points") or 0),
                max_points=float(component.get("max_points") or 0),
                fraction=float(component.get("fraction") or 0),
                evidence=str(component.get("evidence") or ""),
            )
            for component in recommendation.score_breakdown
        ],
        excluded=recommendation.excluded,
        exclusion_reason=recommendation.exclusion_reason,
        explanation=recommendation.explanation,
        effective_from=version.effective_from,
        effective_to=version.effective_to,
        verification_status=version.verification_status,
        is_synthetic=version.is_synthetic,
        citations=citations,
    )


def _recommendation_explanation(
    item: ScoredCandidate, exclusion_reason: str | None
) -> str:
    if exclusion_reason is not None:
        return f"Excluded from the ranked list. {exclusion_reason}"
    matched = [
        f"{component.criterion.replace('_', ' ')}: {component.evidence}"
        for component in item.components
        if component.fraction > 0
    ]
    detail = "; ".join(matched[:4]) if matched else "No positive component evidence."
    return f"{RELEVANCE_NOTE} Score {item.score:.4f}. {detail}"


def _fallback_summary(profile: ProjectProfile) -> str:
    parts = [f"{profile.title}."]
    if profile.objectives:
        parts.append("Recorded objectives: " + "; ".join(profile.objectives[:4]) + ".")
    elif profile.objective_text:
        parts.append(f"Objective: {profile.objective_text}")
    if profile.activities:
        parts.append("Recorded activities: " + "; ".join(profile.activities[:4]) + ".")
    location = ", ".join(
        part for part in (profile.panchayat, profile.block, profile.district) if part
    )
    if location:
        parts.append(f"Location: {location}.")
    return " ".join(parts)[:2_000]


def _clamp_score(value: float) -> Decimal:
    return Decimal(str(max(0.0, min(value, 1.0)))).quantize(Decimal("0.0001"))


def _uuid_or_none(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


def _pairs(versions: list[SchemeVersion]) -> list[tuple[SchemeVersion, SchemeVersion]]:
    return [
        (versions[left], versions[right])
        for left in range(len(versions))
        for right in range(left + 1, len(versions))
    ]


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


__all__ = ["PlanningService", "RequirementPayload"]
