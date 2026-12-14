"""Draft roadmaps contain only recorded stages, documents and blocked flags."""

from __future__ import annotations

from ai.scheme_planning.roadmap import (
    DocumentRequirementView,
    SchemeRoadmapInput,
    StageView,
    build_roadmap,
)


def _selection(**overrides) -> SchemeRoadmapInput:
    values = {
        "scheme_version_id": "version-a",
        "scheme_code": "SYN-TEST-01",
        "scheme_name": "[SYNTHETIC] Test Scheme",
        "stages": (
            StageView(
                stage="application",
                sequence=1,
                title="Synthetic application stage",
                typical_days=30,
                authority_id="authority-1",
                authority_name="Synthetic Authority",
                clause_id="clause-1",
            ),
            StageView(
                stage="approval",
                sequence=2,
                title="Synthetic approval stage",
                typical_days=15,
            ),
        ),
        "documents": (
            DocumentRequirementView(
                document_code="dpr",
                name="Synthetic DPR",
                is_mandatory=True,
                stage="application",
                issuer_authority="Synthetic Department",
                clause_id="clause-2",
            ),
            DocumentRequirementView(
                document_code="estimate",
                name="Synthetic technical estimate",
                is_mandatory=False,
                stage="technical",
            ),
        ),
    }
    values.update(overrides)
    return SchemeRoadmapInput(**values)


def test_stages_and_documents_are_assembled_in_recorded_order() -> None:
    draft = build_roadmap([_selection()])

    assert draft.blocked is False
    assert len(draft.stages) == 4
    assert [stage.sequence for stage in draft.stages] == [1, 2, 3, 4]
    first = draft.stages[0]
    assert first.title == "Synthetic application stage"
    assert first.target_days == 30
    assert first.authority_id == "authority-1"
    assert first.clause_id == "clause-1"
    assert "Recorded for SYN-TEST-01" in first.description
    document_titles = [stage.title for stage in draft.stages[2:]]
    assert document_titles == [
        "Prepare and obtain Synthetic DPR",
        "Prepare and obtain Synthetic technical estimate",
    ]
    assert "Mandatory." in draft.stages[2].description
    assert "Advisory." in draft.stages[3].description
    assert all(stage.status == "planned" for stage in draft.stages)


def test_duplicate_stages_and_documents_across_schemes_are_not_repeated() -> None:
    first = _selection()
    second = _selection(
        scheme_version_id="version-b",
        scheme_code="SYN-TEST-02",
        scheme_name="[SYNTHETIC] Test Scheme B",
    )

    draft = build_roadmap([first, second])

    assert len(draft.stages) == 4
    assert sum(1 for stage in draft.stages if stage.title == "Synthetic application stage") == 1


def test_prohibited_pair_blocks_the_draft_with_an_explicit_stage() -> None:
    draft = build_roadmap(
        [_selection()],
        prohibited_pairs=[("SYN-TEST-01", "SYN-TEST-02")],
    )

    assert draft.blocked is True
    assert draft.stages[0].title == "Resolve prohibited convergence before proceeding"
    assert draft.stages[0].status == "blocked"
    assert "prohibits combining" in draft.stages[0].description
    assert "SYN-TEST-01 with SYN-TEST-02" in draft.stages[0].description
    assert [stage.sequence for stage in draft.stages] == [1, 2, 3, 4, 5]


def test_missing_stages_are_reported_as_a_gap_not_invented() -> None:
    draft = build_roadmap(
        [_selection(stages=(), documents=())]
    )

    assert draft.stages == ()
    assert draft.blocked is False
    assert any("No verified timeline stages" in note for note in draft.limitations)
    assert any("No roadmap stages could be assembled" in note for note in draft.limitations)


def test_no_selection_produces_an_empty_draft_with_a_limitation() -> None:
    draft = build_roadmap([])

    assert draft.stages == ()
    assert draft.blocked is False
    assert any("No scheme was selected" in note for note in draft.limitations)


def test_documents_only_are_still_assembled() -> None:
    draft = build_roadmap([_selection(stages=())])

    assert len(draft.stages) == 2
    assert all(stage.stage in {"application", "technical"} for stage in draft.stages)
    assert any("No verified timeline stages" in note for note in draft.limitations)
