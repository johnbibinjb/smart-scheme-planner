"""Phase 5 end-to-end integration: complete officer workflows through the API.

Every project, document, guideline and rule used here is synthetic test data.
The test proves that authentication, project CRUD, document storage/extraction,
officer fact review, RAG retrieval, planning, deterministic rule evaluation,
review and report generation work together through the public API contracts.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from decimal import Decimal

import psycopg
import pymupdf
import pytest
from conftest import (
    API_PASSWORD,
    BLOCK_KK1,
    DISTRICT_KK,
    PANCHAYAT_KK1,
    SOURCE,
    SV_SYNTHETIC,
    SV_VERIFIED,
    SV_VERIFIED_B,
    USER_ADMIN,
    USER_AUDITOR,
    USER_DISTRICT,
)

GUIDELINE_TEXT = (
    "[SYNTHETIC] Guideline for solar panchayat building projects. Rooftop solar "
    "installation on panchayat buildings is a permitted activity when the "
    "detailed project report records the approved technical estimate."
)


def _pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    try:
        for text in pages:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text, fontsize=9)
        return document.tobytes()
    finally:
        document.close()


def _login(api_client, email: str) -> dict[str, str]:
    response = api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": API_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_project(api_client, headers, codes: list[str], *, title: str) -> dict:
    code = f"SW/E2E/{uuid.uuid4().hex[:8].upper()}"
    response = api_client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "code": code,
            "title": title,
            "objective_text": (
                "Install rooftop solar on synthetic panchayat buildings and record "
                "the approved estimate."
            ),
            "district_id": DISTRICT_KK,
            "block_id": BLOCK_KK1,
            "panchayat_id": PANCHAYAT_KK1,
            "estimated_cost": "750000.00",
            "activities": [
                {
                    "description": "Synthetic rooftop solar installation on panchayat buildings",
                    "estimated_cost": "750000.00",
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    codes.append(code)
    return response.json()


def _upload(api_client, headers, project_id: str, *, document_type: str, text: str):
    return api_client.post(
        f"/api/v1/projects/{project_id}/documents",
        headers=headers,
        data={"document_type": document_type},
        files={"file": (f"{document_type}.pdf", _pdf([text]), "application/pdf")},
    )


@pytest.fixture(scope="module", autouse=True)
def clean_workflow_rows(admin_url: str):
    """Remove rows created by this module; seeded fixtures stay untouched."""

    with psycopg.connect(admin_url, autocommit=True) as conn:
        started = conn.execute("select now()").fetchone()[0]
    yield
    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute("delete from reports where generated_at >= %s", (started,))
        conn.execute("delete from roadmaps where created_at >= %s", (started,))
        conn.execute(
            "delete from convergence_assessments where created_at >= %s", (started,)
        )
        conn.execute("delete from comparisons where created_at >= %s", (started,))
        conn.execute("delete from planning_runs where created_at >= %s", (started,))
        conn.execute("delete from assessment_runs where created_at >= %s", (started,))
        conn.execute(
            "delete from guideline_documents where created_at >= %s", (started,)
        )
        conn.execute("delete from projects where code like 'SW/E2E/%'")


def test_workflow_a_login_project_rag_recommend_compare_converge_roadmap(
    api_client, api_stack, admin
) -> None:
    officer = _login(api_client, "district@example.com")
    admin_headers = _login(api_client, "admin@example.com")

    codes: list[str] = []
    project = _create_project(
        api_client, officer, codes, title="[SYNTHETIC] Solar panchayat E2E"
    )

    # --- Retrieval evidence: index a verified synthetic guideline for scheme A.
    guideline_id = uuid.uuid4()
    storage_key = f"tests/e2e-guideline-{guideline_id.hex}.pdf"
    storage_path = api_stack.app.state.storage.root / storage_key
    storage_path.parent.mkdir(parents=True, exist_ok=True)
    storage_path.write_bytes(_pdf([GUIDELINE_TEXT]))
    admin.execute(
        """
        insert into guideline_documents
            (id, scheme_version_id, source_record_id, title, doc_type,
             version_label, effective_from, verification_status, storage_path,
             language, is_synthetic, verified_by, verified_at)
        values (%s, %s, %s, '[SYNTHETIC] E2E solar guideline',
                'scheme_guideline', 'e2e-v1', '2026-11-01', 'verified', %s,
                'en', true, %s, now())
        """,
        (guideline_id, SV_SYNTHETIC, SOURCE, storage_key, USER_ADMIN),
    )
    admin.commit()

    indexed = api_client.post(
        f"/api/v1/guidelines/{guideline_id}/index", headers=admin_headers
    )
    assert indexed.status_code == 201, indexed.text
    assert indexed.json()["chunks_indexed"] >= 1

    analyzed = api_client.post(
        "/api/v1/planning/analyze",
        headers=officer,
        json={"project_id": project["id"]},
    )
    assert analyzed.status_code == 200, analyzed.text
    analysis = analyzed.json()
    assert analysis["profile"]["project_id"] == project["id"]
    assert analysis["profile"]["estimated_cost"] == 750000.0
    assert any("eligibility decision" in note for note in analysis["limitations"])

    recommended = api_client.post(
        "/api/v1/planning/recommend",
        headers=officer,
        json={"project_id": project["id"], "limit": 10},
    )
    assert recommended.status_code == 200, recommended.text
    recommendation = recommended.json()
    by_version = {
        item["scheme_version_id"]: item for item in recommendation["recommendations"]
    }
    scheme_a = by_version[SV_SYNTHETIC]
    assert scheme_a["excluded"] is False
    assert scheme_a["citations"], "RAG must return the indexed guideline passage"
    citation = scheme_a["citations"][0]
    assert citation["guideline_document_id"] == str(guideline_id)
    assert citation["verification_status"] == "verified"
    assert citation["is_synthetic"] is True
    assert citation["page_from"] >= 1
    assert "not an eligibility determination" in (scheme_a["explanation"] or "")

    compared = api_client.post(
        "/api/v1/planning/compare",
        headers=officer,
        json={
            "project_id": project["id"],
            "scheme_version_ids": [SV_VERIFIED, SV_VERIFIED_B],
        },
    )
    assert compared.status_code == 200, compared.text
    comparison = compared.json()
    assert {item["scheme_version_id"] for item in comparison["items"]} == {
        SV_VERIFIED,
        SV_VERIFIED_B,
    }
    assert all(item["criteria"] for item in comparison["items"])

    converged = api_client.post(
        "/api/v1/planning/convergence",
        headers=officer,
        json={
            "project_id": project["id"],
            "scheme_version_ids": [SV_VERIFIED, SV_VERIFIED_B],
            "combined_funding_pct": 90,
            "conditions_confirmed": True,
        },
    )
    assert converged.status_code == 200, converged.text
    convergence = converged.json()
    assert convergence["outcome"] == "permitted"
    assert convergence["citation"]
    assert convergence["review_required"] is False

    roadmap = api_client.post(
        "/api/v1/planning/roadmap",
        headers=officer,
        json={
            "project_id": project["id"],
            "scheme_version_ids": [SV_VERIFIED, SV_VERIFIED_B],
        },
    )
    assert roadmap.status_code == 200, roadmap.text
    body = roadmap.json()
    assert body["status"] == "draft"
    assert body["blocked"] is False
    assert body["stages"]
    assert not any("approved" in note.lower() for note in body["limitations"])


def test_workflow_b_login_upload_extract_review_assess_report(
    api_client, auth_headers
) -> None:
    officer = _login(api_client, "district@example.com")
    auditor = auth_headers(USER_AUDITOR)

    codes: list[str] = []
    project = _create_project(
        api_client, officer, codes, title="[SYNTHETIC] DPR compliance E2E"
    )
    project_id = project["id"]

    dpr = _upload(
        api_client,
        officer,
        project_id,
        document_type="dpr",
        text=(
            "Synthetic detailed project report for a solar panchayat building. "
            "Estimated cost: 7,50,000 for the synthetic works."
        ),
    )
    assert dpr.status_code == 201, dpr.text
    estimate = _upload(
        api_client,
        officer,
        project_id,
        document_type="estimate",
        text="Synthetic technical estimate for the solar panchayat building.",
    )
    assert estimate.status_code == 201, estimate.text

    extracted = api_client.post(
        f"/api/v1/documents/{dpr.json()['id']}/extract", headers=officer
    )
    assert extracted.status_code == 201, extracted.text
    extraction = extracted.json()
    assert extraction["page_count"] == 1
    assert extraction["model_name"] == "heuristic"
    facts = {fact["field_key"]: fact for fact in extraction["facts"]}
    assert "fact.cost" in facts
    assert Decimal(facts["fact.cost"]["value_num"]) == Decimal(750000)
    assert facts["fact.cost"]["page_no"] == 1

    confirmed = api_client.post(
        f"/api/v1/facts/{facts['fact.cost']['id']}/review",
        headers=officer,
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["fact"]["status"] == "confirmed"
    assert confirmed.json()["fact"]["reviewed_by"] == USER_DISTRICT

    first = api_client.post(
        "/api/v1/compliance/assess",
        headers=officer,
        json={"project_id": project_id, "scheme_version_id": SV_VERIFIED},
    )
    assert first.status_code == 201, first.text
    assessment = first.json()
    results = {item["rule_code"]: item for item in assessment["results"]}
    assert results["SYN-TEST-ELIG-001"]["status"] == "PASS"
    assert results["SYN-TEST-FIN-002"]["status"] == "PENDING"
    assert "fiscal_year" in results["SYN-TEST-FIN-002"]["reason"]
    assert results["SYN-TEST-ELIG-001"]["evidence_document_id"] == dpr.json()["id"]
    assert assessment["evidence_sufficiency"] == "partial"
    assert any(
        item["item_type"] == "data" and "fiscal" in item["description"].lower()
        for item in assessment["missing_items"]
    )

    # An officer corrects the missing project data and reruns the deterministic rules.
    updated = api_client.patch(
        f"/api/v1/projects/{project_id}",
        headers=officer,
        json={"fiscal_year": "2026-27"},
    )
    assert updated.status_code == 200, updated.text

    second = api_client.post(
        "/api/v1/compliance/assess",
        headers=officer,
        json={"project_id": project_id, "scheme_version_id": SV_VERIFIED},
    )
    assert second.status_code == 201, second.text
    rerun = second.json()
    rerun_results = {item["rule_code"]: item for item in rerun["results"]}
    assert rerun_results["SYN-TEST-ELIG-001"]["status"] == "PASS"
    assert rerun_results["SYN-TEST-FIN-002"]["status"] == "PASS"
    assert rerun["evidence_sufficiency"] == "sufficient"

    review = api_client.post(
        f"/api/v1/compliance/assessments/{rerun['id']}/reviews",
        headers=officer,
        json={
            "note": "Synthetic officer review after checking the corrected fiscal year.",
            "disagrees_with_result": False,
        },
    )
    assert review.status_code == 201, review.text
    assert review.json()["disagrees_with_result"] is False

    report = api_client.get(
        f"/api/v1/compliance/assessments/{rerun['id']}/report", headers=officer
    )
    assert report.status_code == 200, report.text
    payload = report.json()
    assert payload["status"] == "draft"
    assert payload["assessment_run_id"] == rerun["id"]
    snapshot = payload["content_snapshot"]
    assert snapshot["scheme"]["code"] == "SYN-TEST-01"
    assert snapshot["rule_set"]["id"] == rerun["rule_set_id"]
    assert all(item["citation"] for item in snapshot["results"])
    assert "not an administrative" in snapshot["notice"]
    recomputed = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
    ).hexdigest()
    assert payload["checksum_sha256"] == recomputed

    denied = api_client.get(
        f"/api/v1/compliance/assessments/{rerun['id']}/report", headers=auditor
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "permission_denied"
