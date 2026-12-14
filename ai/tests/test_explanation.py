"""Model explanations cannot change or contradict deterministic statuses."""

from __future__ import annotations

from ai.compliance.explanation import explain_results
from ai.errors import ProviderResponseInvalid
from ai.llm.gemini import DisabledGeminiClient
from ai.tests.fakes import FakeGeminiClient

PROJECT = {"title": "[SYNTHETIC] Project"}
SCHEME = {"code": "SYN-TEST-01"}
RESULTS = [
    {
        "rule_code": "SYN-ELIG-001",
        "status": "PASS",
        "reason": "The recorded cost meets the threshold.",
    },
    {
        "rule_code": "SYN-FIN-002",
        "status": "PENDING",
        "reason": "A fiscal year is required.",
    },
]


def _payload(**overrides) -> dict:
    values = {
        "explanations": [
            {
                "rule_code": "SYN-ELIG-001",
                "explanation": "The recorded cost meets the threshold; the check is recorded as PASS.",
                "corrective_actions": ["No action is required for this check."],
            },
            {
                "rule_code": "SYN-FIN-002",
                "explanation": "The check is recorded as PENDING because a fiscal year is required.",
                "corrective_actions": ["Provide the fiscal year."],
            },
        ],
        "limitations": ["Synthetic explanation limitation."],
    }
    values.update(overrides)
    return values


def test_without_a_model_the_recorded_reasons_are_explained() -> None:
    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=DisabledGeminiClient(),
    )

    assert set(result.explanations) == {"SYN-ELIG-001", "SYN-FIN-002"}
    assert result.explanations["SYN-ELIG-001"].explanation == (
        "Rule SYN-ELIG-001 recorded PASS. The recorded cost meets the threshold."
    )
    assert result.explanations["SYN-FIN-002"].explanation.startswith(
        "Rule SYN-FIN-002 recorded PENDING."
    )
    assert any("no Gemini key" in note for note in result.limitations)


def test_valid_model_explanations_are_merged_without_status_changes() -> None:
    fake = FakeGeminiClient(_payload())

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[{"clause_no": "4.2", "document_title": "[SYNTHETIC] Guideline"}],
        gemini=fake,
    )

    assert result.explanations["SYN-ELIG-001"].model == "fake-gemini"
    assert result.explanations["SYN-ELIG-001"].corrective_actions == (
        "No action is required for this check.",
    )
    assert result.explanations["SYN-FIN-002"].model == "fake-gemini"
    assert "Synthetic explanation limitation." in result.limitations
    assert fake.calls and "authoritative" in fake.calls[0]["system_prompt"].lower()


def test_a_pass_explanation_that_claims_failure_is_discarded() -> None:
    fake = FakeGeminiClient(
        _payload(
            explanations=[
                {
                    "rule_code": "SYN-ELIG-001",
                    "explanation": "This check failed because the cost is too low.",
                    "corrective_actions": [],
                }
            ]
        )
    )

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=fake,
    )

    assert result.explanations["SYN-ELIG-001"].model is None
    assert result.explanations["SYN-ELIG-001"].explanation.startswith(
        "Rule SYN-ELIG-001 recorded PASS."
    )
    assert any("contradicted the recorded status" in note for note in result.limitations)


def test_an_explanation_claiming_approval_is_discarded() -> None:
    fake = FakeGeminiClient(
        _payload(
            explanations=[
                {
                    "rule_code": "SYN-ELIG-001",
                    "explanation": "The project is eligible for sanction.",
                    "corrective_actions": [],
                }
            ]
        )
    )

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=fake,
    )

    assert result.explanations["SYN-ELIG-001"].model is None
    assert any("contradicted the recorded status" in note for note in result.limitations)


def test_a_pending_explanation_that_claims_completion_is_discarded() -> None:
    fake = FakeGeminiClient(
        _payload(
            explanations=[
                {
                    "rule_code": "SYN-FIN-002",
                    "explanation": "The requirement is satisfied.",
                    "corrective_actions": [],
                }
            ]
        )
    )

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=fake,
    )

    assert result.explanations["SYN-FIN-002"].model is None
    assert "recorded PENDING" in result.explanations["SYN-FIN-002"].explanation


def test_unknown_rule_codes_are_ignored() -> None:
    fake = FakeGeminiClient(
        _payload(
            explanations=[
                {
                    "rule_code": "SYN-UNKNOWN-999",
                    "explanation": "Synthetic explanation.",
                    "corrective_actions": [],
                }
            ]
        )
    )

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=fake,
    )

    assert "SYN-UNKNOWN-999" not in result.explanations
    assert result.explanations["SYN-ELIG-001"].model is None


def test_invalid_model_output_falls_back_to_recorded_reasons() -> None:
    fake = FakeGeminiClient(ProviderResponseInvalid("synthetic failure"))

    result = explain_results(
        project=PROJECT,
        scheme=SCHEME,
        results=RESULTS,
        citations=[],
        gemini=fake,
    )

    assert result.explanations["SYN-ELIG-001"].model is None
    assert any("unavailable or returned invalid output" in note for note in result.limitations)
