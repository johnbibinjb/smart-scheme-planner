"""Required-document and missing-item checks are deterministic and actionable."""

from __future__ import annotations

from ai.compliance.documents import (
    RequiredDocumentView,
    RuleOutcomeView,
    check_required_documents,
    missing_items_for_outcome,
)


def _required() -> list[RequiredDocumentView]:
    return [
        RequiredDocumentView(
            document_code="resolution",
            name="Panchayat Resolution",
            is_mandatory=False,
            stage="application",
        ),
        RequiredDocumentView(
            document_code="dpr",
            name="Detailed Project Report",
            is_mandatory=True,
            stage="application",
            issuer_authority="Synthetic Department",
            clause_id="clause-1",
        ),
        RequiredDocumentView(
            document_code="estimate",
            name="Technical Estimate",
            is_mandatory=True,
            stage="technical",
            issuer_authority="Synthetic Engineer",
        ),
    ]


def test_documents_are_matched_case_insensitively_and_missing_ones_stay_pending() -> None:
    checks = check_required_documents(_required(), {"DPR"})
    by_code = {check.document_code: check for check in checks}

    assert by_code["dpr"].status == "PASS"
    assert by_code["dpr"].is_mandatory is True
    assert by_code["dpr"].priority == 2

    assert by_code["estimate"].status == "PENDING"
    assert by_code["estimate"].missing is True
    assert by_code["estimate"].priority == 1
    assert "Upload Technical Estimate issued by Synthetic Engineer." == (
        by_code["estimate"].corrective_action
    )

    assert by_code["resolution"].status == "PENDING"
    assert by_code["resolution"].priority == 4


def test_document_checks_are_ordered_by_stage_then_name() -> None:
    checks = check_required_documents(_required(), set())
    assert [check.document_code for check in checks] == ["dpr", "resolution", "estimate"]


def test_completed_rule_outcomes_produce_no_missing_items() -> None:
    outcome = RuleOutcomeView(
        rule_id="rule-1",
        rule_code="SYN-ELIG-001",
        category="eligibility",
        severity="blocking",
        status="PASS",
        reason="Synthetic pass.",
    )
    assert missing_items_for_outcome(outcome).items == ()


def test_missing_inputs_become_data_items_with_priority() -> None:
    outcome = RuleOutcomeView(
        rule_id="rule-1",
        rule_code="SYN-FIN-002",
        category="financial",
        severity="blocking",
        status="PENDING",
        reason="A fiscal year is required.",
        missing_inputs=("project.fiscal_year",),
    )
    items = missing_items_for_outcome(outcome).items

    data_items = [item for item in items if item.item_type == "data"]
    assert len(data_items) == 1
    assert data_items[0].priority == 1
    assert data_items[0].rule_id == "rule-1"
    assert "project.fiscal_year" in data_items[0].description
    assert "Enter or confirm" in data_items[0].corrective_action


def test_missing_evidence_becomes_document_or_approval_items() -> None:
    document = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-1",
            rule_code="SYN-DOC-001",
            category="documentation",
            severity="major",
            status="PENDING",
            reason="A DPR is required.",
            missing_evidence=("dpr",),
        )
    ).items
    approval = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-2",
            rule_code="SYN-APP-001",
            category="approval",
            severity="blocking",
            status="PENDING",
            reason="An approval is required.",
            missing_evidence=("noc",),
        )
    ).items

    assert document[0].item_type == "document"
    assert document[0].required_document_code == "dpr"
    assert document[0].priority == 3
    assert approval[0].item_type == "approval"
    assert approval[0].required_document_code == "noc"
    assert approval[0].priority == 1


def test_documentation_and_approval_categories_without_evidence_still_produce_items() -> None:
    documentation = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-1",
            rule_code="SYN-DOC-001",
            category="documentation",
            severity="major",
            status="PENDING",
            reason="Documents are required.",
            required_documents=("dpr", "estimate"),
        )
    ).items
    approval = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-2",
            rule_code="SYN-APP-001",
            category="approval",
            severity="major",
            status="PENDING",
            reason="An approval is required.",
        )
    ).items

    assert [item.required_document_code for item in documentation] == ["dpr", "estimate"]
    assert all(item.item_type == "document" for item in documentation)
    assert len(approval) == 1
    assert approval[0].item_type == "approval"
    assert "approval record" in approval[0].description


def test_financial_category_adds_a_financial_item() -> None:
    items = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-1",
            rule_code="SYN-FIN-002",
            category="financial",
            severity="major",
            status="PENDING",
            reason="A financial value is required.",
            missing_inputs=("project.estimated_cost",),
        )
    ).items

    assert {item.item_type for item in items} == {"data", "financial"}
    assert any("financial fact is missing" in item.description for item in items)


def test_missing_items_are_deduplicated() -> None:
    items = missing_items_for_outcome(
        RuleOutcomeView(
            rule_id="rule-1",
            rule_code="SYN-FIN-002",
            category="financial",
            severity="major",
            status="PENDING",
            reason="A value is required.",
            missing_inputs=("project.fiscal_year", "project.fiscal_year"),
        )
    ).items

    assert len(items) == 2
    assert sum(1 for item in items if item.item_type == "data") == 1
