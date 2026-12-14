"""Deterministic compliance assessment execution and report generation.

The rule evaluator is authoritative. Gemini may produce a guarded explanation,
but a status is only ever written from :func:`app.rules.evaluator.evaluate_rule`.
Missing facts and documents become ``PENDING`` checks and typed missing items.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, date, datetime
from typing import Any

from ai.compliance.documents import (
    RequiredDocumentView,
    RuleOutcomeView,
    check_required_documents,
    missing_items_for_outcome,
)
from ai.compliance.explanation import ExplanationResult, explain_results
from sqlalchemy.orm import Session

from app.core.errors import NotFound, UnprocessableEntity
from app.database.session import evaluator_write_context
from app.models.catalogue import SchemeVersion
from app.models.enums import (
    CheckStatus,
    EvidenceSufficiency,
    RunStatus,
    VerificationStatus,
)
from app.models.planning import Report
from app.models.rules import (
    AssessmentMissingItem,
    AssessmentRun,
    CheckResult,
    OfficerReview,
)
from app.repositories.audit import AuditRepository
from app.repositories.engine import EngineRepository
from app.rules.evaluator import evaluate_rule
from app.schemas.compliance import (
    AssessmentResponse,
    OfficerReviewResponse,
    ReportResponse,
)
from app.schemas.planning import CitationResponse
from app.security.principal import Principal
from app.services.ai_runtime import AIRuntime
from app.services.compliance import ComplianceService
from app.services.engine_support import (
    assessment_day,
    build_rule_inputs,
    citation_from_clause,
    citation_snapshot,
    evidence_document_for,
    load_project,
    present_evidence_codes,
    project_documents,
    project_facts,
    resolve_guideline_document,
    resolve_rule_set,
    rule_citation,
)


class AssessmentEngineService:
    def __init__(self, session: Session, runtime: AIRuntime | None) -> None:
        self.session = session
        self.runtime = runtime
        self.repository = EngineRepository(session)
        self.audit = AuditRepository(session)

    def assess(
        self,
        principal: Principal,
        *,
        project_id: uuid.UUID,
        scheme_version_id: uuid.UUID,
        guideline_document_id: uuid.UUID | None,
        rule_set_id: uuid.UUID | None,
        assessment_date: date | None,
        request_id: str | None = None,
    ) -> AssessmentResponse:
        project = load_project(self.session, principal, project_id)
        on_date = assessment_day(assessment_date)
        version = self.repository.get_version(scheme_version_id)
        if version is None or version.verification_status != VerificationStatus.VERIFIED:
            raise NotFound("A verified scheme version was not found")
        if version.effective_from > on_date or (
            version.effective_to is not None and version.effective_to <= on_date
        ):
            raise UnprocessableEntity(
                "The scheme version is not effective on the assessment date"
            )

        rule_sets = self.repository.verified_rule_sets(
            scheme_version_id=version.id, on_date=on_date
        )
        rule_set = resolve_rule_set(
            rule_sets=rule_sets,
            explicit_id=rule_set_id,
            scheme_version_id=version.id,
            on_date=on_date,
            repository=self.repository,
        )
        documents = self.repository.verified_guideline_documents(
            scheme_version_id=version.id, on_date=on_date
        )
        guideline = resolve_guideline_document(
            documents=documents,
            explicit_id=guideline_document_id,
            scheme_version_id=version.id,
        )

        facts = project_facts(self.session, project.id)
        files = project_documents(self.session, project.id)
        evidence_codes = present_evidence_codes(files)
        inputs = build_rule_inputs(project, facts)

        evaluated: list[_RuleOutcome] = []
        for rule in sorted(rule_set.rules, key=lambda row: row.rule_code):
            if rule.verification_status != VerificationStatus.VERIFIED:
                evaluated.append(
                    _RuleOutcome(
                        rule=rule,
                        status=CheckStatus.PENDING,
                        reason=(
                            "This rule is not verified and was not evaluated. An "
                            "unverified rule cannot produce a compliance result."
                        ),
                        inputs_used={},
                        missing_inputs=(),
                        missing_evidence=(),
                        evidence_document_id=None,
                    )
                )
                continue
            result = evaluate_rule(
                required_inputs=rule.required_inputs,
                expression=rule.expression,
                expected_evidence=rule.expected_evidence,
                inputs=inputs,
                evidence_present=sorted(evidence_codes),
            )
            evaluated.append(
                _RuleOutcome(
                    rule=rule,
                    status=CheckStatus(result.status.value),
                    reason=result.reason,
                    inputs_used=result.inputs_used,
                    missing_inputs=result.missing_inputs,
                    missing_evidence=result.missing_evidence,
                    evidence_document_id=_evidence_document_id(rule, files),
                )
            )

        missing_rows = _missing_items(evaluated, version, evidence_codes)
        evidence_sufficiency = _evidence_sufficiency(evaluated)

        explanations = self._explanations(
            project=project,
            version=version,
            evaluated=evaluated,
        )
        citation_rows = [
            citation_snapshot(citation)
            for citation in _citations(evaluated)
        ]

        now = datetime.now(UTC)
        gemini = self.runtime.gemini if self.runtime else None
        run = AssessmentRun(
            project_id=project.id,
            scheme_version_id=version.id,
            rule_set_id=rule_set.id,
            guideline_document_id=guideline.id,
            status=RunStatus.COMPLETED,
            evidence_sufficiency=evidence_sufficiency,
            model_provider="gemini" if gemini and gemini.available else None,
            model_name=gemini.model_name if gemini and gemini.available else None,
            prompt_version=explanations.prompt_version,
            retrieval_snapshot=citation_rows,
            initiated_by=principal.user_id,
            started_at=now,
            completed_at=now,
        )
        with evaluator_write_context(self.session):
            self.session.add(run)
            self.session.flush()
            for outcome in evaluated:
                explanation = explanations.explanations.get(outcome.rule.rule_code)
                self.session.add(
                    CheckResult(
                        assessment_run_id=run.id,
                        rule_id=outcome.rule.id,
                        status=outcome.status,
                        reason=outcome.reason,
                        inputs_used=outcome.inputs_used,
                        clause_id=outcome.rule.clause_id,
                        evidence_document_id=outcome.evidence_document_id,
                        evidence_page_no=None,
                        explanation=explanation.explanation if explanation else None,
                        explanation_model=explanation.model if explanation else None,
                    )
                )
            for item in missing_rows:
                self.session.add(
                    AssessmentMissingItem(
                        assessment_run_id=run.id,
                        item_type=item["item_type"],
                        description=item["description"],
                        rule_id=item["rule_id"],
                        required_document_code=item["required_document_code"],
                        corrective_action=item["corrective_action"],
                        priority=item["priority"],
                    )
                )
            self.session.flush()

        self.audit.record(
            action="compliance.assessed",
            actor_user_id=principal.user_id,
            entity_type="assessment_run",
            entity_id=run.id,
            after={
                "project_id": str(project.id),
                "scheme_version_id": str(version.id),
                "rule_set_id": str(rule_set.id),
                "results": len(evaluated),
                "evidence_sufficiency": evidence_sufficiency.value,
            },
            request_id=request_id,
        )
        return ComplianceService(self.session).get(principal, run.id)

    def review(
        self,
        principal: Principal,
        *,
        assessment_id: uuid.UUID,
        note: str,
        disagrees_with_result: bool,
        request_id: str | None = None,
    ) -> OfficerReviewResponse:
        run = self._authorised_run(principal, assessment_id)
        review = OfficerReview(
            assessment_run_id=run.id,
            reviewer_id=principal.user_id,
            note=note,
            disagrees_with_result=disagrees_with_result,
        )
        self.session.add(review)
        self.session.flush()
        self.audit.record(
            action="compliance.reviewed",
            actor_user_id=principal.user_id,
            entity_type="officer_review",
            entity_id=review.id,
            after={"assessment_run_id": str(run.id)},
            request_id=request_id,
        )
        return OfficerReviewResponse(
            id=review.id,
            reviewer_id=review.reviewer_id,
            reviewer_name=principal.full_name,
            note=review.note,
            disagrees_with_result=review.disagrees_with_result,
            created_at=review.created_at,
        )

    def generate_report(
        self,
        principal: Principal,
        *,
        assessment_id: uuid.UUID,
        request_id: str | None = None,
    ) -> ReportResponse:
        if not principal.has_capability("reports:generate"):
            from app.core.errors import PermissionDenied

            raise PermissionDenied("Your role cannot generate compliance reports")
        run = self._authorised_run(principal, assessment_id)
        if run.status != RunStatus.COMPLETED:
            raise UnprocessableEntity(
                "Only a completed assessment can be included in a report"
            )
        snapshot = _report_snapshot(run, principal)
        encoded = json.dumps(
            snapshot, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
        report = Report(
            project_id=run.project_id,
            report_type="compliance",
            assessment_run_id=run.id,
            planning_run_id=None,
            status="draft",
            content_snapshot=snapshot,
            storage_path=None,
            checksum_sha256=hashlib.sha256(encoded).hexdigest(),
            generated_by=principal.user_id,
            generated_at=datetime.now(UTC),
        )
        self.session.add(report)
        self.session.flush()
        self.audit.record(
            action="report.generated",
            actor_user_id=principal.user_id,
            entity_type="report",
            entity_id=report.id,
            after={
                "project_id": str(run.project_id),
                "assessment_run_id": str(run.id),
                "report_type": "compliance",
                "checksum_sha256": report.checksum_sha256,
            },
            request_id=request_id,
        )
        return ReportResponse(
            id=report.id,
            project_id=report.project_id,
            assessment_run_id=report.assessment_run_id,
            report_type=report.report_type,
            status=report.status,
            generated_by=report.generated_by,
            generated_at=report.generated_at,
            checksum_sha256=report.checksum_sha256,
            content_snapshot=report.content_snapshot,
        )

    # ------------------------------------------------------------------
    def _authorised_run(self, principal: Principal, assessment_id: uuid.UUID):
        run = ComplianceService(self.session).repository.get(assessment_id)
        if run is None:
            raise NotFound("Assessment not found")
        project = run.project
        if not principal.can_access_scope(
            project.district_id, project.block_id, project.panchayat_id
        ):
            raise NotFound("Assessment not found")
        return run

    def _explanations(
        self,
        *,
        project,
        version: SchemeVersion,
        evaluated: list[_RuleOutcome],
    ) -> ExplanationResult:
        results = [
            {
                "rule_code": outcome.rule.rule_code,
                "title": outcome.rule.title,
                "category": outcome.rule.category.value,
                "severity": outcome.rule.severity,
                "status": outcome.status.value,
                "reason": outcome.reason,
            }
            for outcome in evaluated
        ]
        citations = [
            citation.model_dump(mode="json") for citation in _citations(evaluated)
        ]
        gemini = self.runtime.gemini if self.runtime else None
        if gemini is None:
            from ai.llm.gemini import DisabledGeminiClient

            gemini = DisabledGeminiClient()
        return explain_results(
            project={
                "code": project.code,
                "title": project.title,
                "district": project.district.name if project.district else None,
            },
            scheme={
                "code": version.scheme.code,
                "name": version.scheme.name,
                "version_no": version.version_no,
            },
            results=results,
            citations=citations,
            gemini=gemini,
        )


class _RuleOutcome:
    __slots__ = (
        "evidence_document_id",
        "inputs_used",
        "missing_evidence",
        "missing_inputs",
        "reason",
        "rule",
        "status",
    )

    def __init__(
        self,
        *,
        rule,
        status: CheckStatus,
        reason: str,
        inputs_used: dict[str, Any],
        missing_inputs: tuple[str, ...],
        missing_evidence: tuple[str, ...],
        evidence_document_id: uuid.UUID | None,
    ) -> None:
        self.rule = rule
        self.status = status
        self.reason = reason
        self.inputs_used = inputs_used
        self.missing_inputs = missing_inputs
        self.missing_evidence = missing_evidence
        self.evidence_document_id = evidence_document_id


def _evidence_document_id(rule, documents) -> uuid.UUID | None:
    expected = rule.expected_evidence.get("documents", []) if rule.expected_evidence else []
    if not isinstance(expected, list):
        return None
    for code in expected:
        if isinstance(code, str):
            document = evidence_document_for(documents, code)
            if document is not None:
                return document.id
    return None


def _missing_items(
    evaluated: list[_RuleOutcome], version: SchemeVersion, evidence_codes: set[str]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str | None]] = set()
    for outcome in evaluated:
        if outcome.rule.verification_status != VerificationStatus.VERIFIED:
            key = ("data", f"Unverified rule {outcome.rule.rule_code}", None)
            if key not in seen:
                seen.add(key)
                rows.append(
                    {
                        "item_type": "data",
                        "description": (
                            f"Rule {outcome.rule.rule_code} is stored in a verified rule "
                            "set but is itself unverified, so it could not be evaluated."
                        ),
                        "rule_id": outcome.rule.id,
                        "required_document_code": None,
                        "corrective_action": (
                            "An authorised reviewer must verify the rule before it can "
                            "be used."
                        ),
                        "priority": 1,
                    }
                )
            continue
        view = RuleOutcomeView(
            rule_id=str(outcome.rule.id),
            rule_code=outcome.rule.rule_code,
            category=outcome.rule.category.value,
            severity=outcome.rule.severity,
            status=outcome.status.value,
            reason=outcome.reason,
            missing_inputs=outcome.missing_inputs,
            missing_evidence=outcome.missing_evidence,
            required_documents=tuple(
                code
                for code in (
                    outcome.rule.expected_evidence.get("documents", [])
                    if outcome.rule.expected_evidence
                    else []
                )
                if isinstance(code, str)
            ),
        )
        for item in missing_items_for_outcome(view).items:
            key = (item.item_type, item.description, item.required_document_code)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "item_type": item.item_type,
                    "description": item.description,
                    "rule_id": uuid.UUID(item.rule_id) if item.rule_id else None,
                    "required_document_code": item.required_document_code,
                    "corrective_action": item.corrective_action,
                    "priority": item.priority,
                }
            )

    required = [
        RequiredDocumentView(
            document_code=document.document_code,
            name=document.name,
            is_mandatory=document.is_mandatory,
            stage=document.stage,
            issuer_authority=(
                document.issuer_authority.name if document.issuer_authority else None
            ),
            clause_id=str(document.clause_id) if document.clause_id else None,
        )
        for document in version.required_documents
    ]
    for check in check_required_documents(required, evidence_codes):
        if not check.missing:
            continue
        key = ("document", check.description, check.document_code)
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "item_type": "document",
                "description": check.description,
                "rule_id": None,
                "required_document_code": check.document_code,
                "corrective_action": check.corrective_action,
                "priority": check.priority,
            }
        )
    rows.sort(key=lambda item: (item["priority"], item["description"]))
    return rows


def _evidence_sufficiency(evaluated: list[_RuleOutcome]) -> EvidenceSufficiency:
    if not evaluated:
        return EvidenceSufficiency.INSUFFICIENT
    pending = sum(1 for outcome in evaluated if outcome.status == CheckStatus.PENDING)
    if pending == 0:
        return EvidenceSufficiency.SUFFICIENT
    if pending == len(evaluated):
        return EvidenceSufficiency.INSUFFICIENT
    return EvidenceSufficiency.PARTIAL


def _citations(evaluated: list[_RuleOutcome]) -> list[CitationResponse]:
    citations: list[CitationResponse] = []
    seen: set[str] = set()
    for outcome in evaluated:
        citation = rule_citation(outcome.rule)
        if citation is None or not citation.clause_id or citation.clause_id in seen:
            continue
        seen.add(citation.clause_id)
        citations.append(citation)
    return citations


def _report_snapshot(run: AssessmentRun, principal: Principal) -> dict[str, Any]:
    scheme = run.scheme_version.scheme
    project = run.project
    return {
        "report_type": "compliance",
        "notice": (
            "This report records deterministic rule checks and guideline references. "
            "It is a decision-support record, not an administrative, financial or "
            "statutory approval."
        ),
        "generated_by": str(principal.user_id),
        "project": {
            "id": str(project.id),
            "code": project.code,
            "title": project.title,
            "district": project.district.name if project.district else None,
            "block": project.block.name if project.block else None,
            "panchayat": project.panchayat.name if project.panchayat else None,
        },
        "scheme": {
            "id": str(scheme.id),
            "code": scheme.code,
            "name": scheme.name,
            "version_id": str(run.scheme_version_id),
            "version_no": run.scheme_version.version_no,
            "is_synthetic": run.scheme_version.is_synthetic,
        },
        "guideline": {
            "id": str(run.guideline_document_id),
            "title": run.guideline_document.title,
            "version_label": run.guideline_document.version_label,
            "verification_status": run.guideline_document.verification_status.value,
            "effective_from": (
                run.guideline_document.effective_from.isoformat()
                if run.guideline_document.effective_from
                else None
            ),
            "effective_to": (
                run.guideline_document.effective_to.isoformat()
                if run.guideline_document.effective_to
                else None
            ),
        },
        "rule_set": {
            "id": str(run.rule_set_id),
            "name": run.rule_set.name,
            "verification_status": run.rule_set.verification_status.value,
        },
        "assessment": {
            "id": str(run.id),
            "status": run.status.value,
            "evidence_sufficiency": (
                run.evidence_sufficiency.value if run.evidence_sufficiency else None
            ),
            "model_provider": run.model_provider,
            "model_name": run.model_name,
            "prompt_version": run.prompt_version,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        },
        "results": [
            {
                "rule_id": str(result.rule_id),
                "rule_code": result.rule.rule_code,
                "title": result.rule.title,
                "category": result.rule.category.value,
                "severity": result.rule.severity,
                "status": result.status.value,
                "reason": result.reason,
                "inputs_used": result.inputs_used,
                "explanation": result.explanation,
                "citation": (
                    citation_from_clause(result.clause).model_dump(mode="json")
                    if result.clause
                    else None
                ),
            }
            for result in sorted(run.results, key=lambda row: row.rule.rule_code)
        ],
        "missing_items": [
            {
                "item_type": item.item_type.value,
                "description": item.description,
                "required_document_code": item.required_document_code,
                "corrective_action": item.corrective_action,
                "priority": item.priority,
            }
            for item in sorted(
                run.missing_items, key=lambda row: (row.priority, row.description)
            )
        ],
        "reviews": [
            {
                "reviewer_id": str(review.reviewer_id),
                "note": review.note,
                "disagrees_with_result": review.disagrees_with_result,
                "created_at": review.created_at.isoformat(),
            }
            for review in sorted(run.reviews, key=lambda row: row.created_at)
        ],
        "limitations": [
            (
                "A PENDING result means the required fact, document or approval is not "
                "available; it is not a pass."
            ),
            "A PASS result does not grant approval or sanction.",
        ],
    }


__all__ = ["AssessmentEngineService"]
