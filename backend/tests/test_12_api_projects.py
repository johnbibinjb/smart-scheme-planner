"""Project CRUD, scope enforcement and audit behaviour over the real database."""

from __future__ import annotations

import uuid

import pytest
from conftest import (
    BLOCK_KK1,
    DISTRICT_KK,
    PANCHAYAT_KK1,
    PROJECT_KK,
    PROJECT_KK_DRAFT,
    PROJECT_TVL,
    USER_ADMIN,
    USER_AUDITOR,
    USER_BLOCK_TVL,
    USER_DISTRICT,
)

PROJECT_PAYLOAD = {
    "title": "Synthetic solar pump project",
    "district_id": DISTRICT_KK,
    "block_id": BLOCK_KK1,
    "panchayat_id": PANCHAYAT_KK1,
    "estimated_cost": "100000.00",
    "fiscal_year": "2026-27",
    "objectives": [{"statement": "Provide reliable drinking water", "sequence": 1}],
    "activities": [
        {
            "description": "Install a solar-powered pump",
            "quantity": "1",
            "unit": "unit",
            "estimated_cost": "75000.00",
        }
    ],
    "budgets": [
        {"component": "Equipment", "amount": "75000.00", "fiscal_year": "2026-27"}
    ],
    "location": {
        "latitude": "8.08",
        "longitude": "77.55",
        "location_type": "site",
        "address": "Synthetic address for tests",
    },
}


@pytest.fixture()
def created_project(api_client, auth_headers, delete_api_projects):
    code = f"SW/TEST/{uuid.uuid4().hex[:8].upper()}"
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={**PROJECT_PAYLOAD, "code": code},
    )
    assert response.status_code == 201, response.text
    delete_api_projects(code)
    return response.json()


def _project_ids(response) -> set[uuid.UUID]:
    return {uuid.UUID(item["id"]) for item in response.json()["items"]}


def test_project_list_is_scoped_by_district(api_client, auth_headers) -> None:
    response = api_client.get(
        "/api/v1/projects", headers=auth_headers(USER_DISTRICT), params={"page_size": 100}
    )
    assert response.status_code == 200
    ids = _project_ids(response)
    assert {uuid.UUID(PROJECT_KK), uuid.UUID(PROJECT_KK_DRAFT)} <= ids
    assert uuid.UUID(PROJECT_TVL) not in ids


def test_block_officer_cannot_read_another_districts_project(
    api_client, auth_headers
) -> None:
    response = api_client.get(
        f"/api/v1/projects/{PROJECT_KK}", headers=auth_headers(USER_BLOCK_TVL)
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_admin_and_auditor_see_projects_across_districts(api_client, auth_headers) -> None:
    expected = {
        uuid.UUID(PROJECT_KK),
        uuid.UUID(PROJECT_TVL),
        uuid.UUID(PROJECT_KK_DRAFT),
    }
    for user_id in (USER_ADMIN, USER_AUDITOR):
        response = api_client.get(
            "/api/v1/projects", headers=auth_headers(user_id), params={"page_size": 100}
        )
        assert response.status_code == 200
        assert expected <= _project_ids(response)


def test_get_project_returns_nested_data_and_document_count(
    api_client, auth_headers
) -> None:
    response = api_client.get(
        f"/api/v1/projects/{PROJECT_KK}", headers=auth_headers(USER_DISTRICT)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "KK/SYN/2026/001"
    assert body["district"]["name"] == "Kanniyakumari"
    assert body["block"]["name"] == "Agastheeswaram"
    assert body["documents_count"] == 1
    assert body["created_by_name"] == "Synthetic District Officer"
    assert body["status_history"] == []


def test_create_project_persists_nested_rows_status_and_audit(
    api_client, auth_headers, admin, created_project
) -> None:
    body = created_project
    assert body["code"].startswith("SW/TEST/")
    assert body["status"] == "draft"
    assert body["district"]["id"] == DISTRICT_KK
    assert body["objectives"][0]["statement"] == "Provide reliable drinking water"
    assert body["activities"][0]["unit"] == "unit"
    assert body["budgets"][0]["amount"] == "75000.00"
    assert body["location"]["location_type"] == "site"
    assert [entry["to_status"] for entry in body["status_history"]] == ["draft"]

    audit = admin.execute(
        "select actor_user_id, after from audit_events "
        "where action = 'project.created' and entity_id = %s",
        (uuid.UUID(body["id"]),),
    ).fetchone()
    assert audit is not None
    assert str(audit[0]) == USER_DISTRICT
    assert audit[1]["code"] == body["code"]


def test_generated_codes_are_unique(api_client, auth_headers, delete_api_projects) -> None:
    codes: set[str] = set()
    for index in range(2):
        response = api_client.post(
            "/api/v1/projects",
            headers=auth_headers(USER_DISTRICT),
            json={**PROJECT_PAYLOAD, "title": f"Synthetic generated code {index}"},
        )
        assert response.status_code == 201, response.text
        code = response.json()["code"]
        delete_api_projects(code)
        assert code.startswith("SW/KK/")
        codes.add(code)
    assert len(codes) == 2


def test_create_project_outside_scope_is_denied(api_client, auth_headers) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={
            **PROJECT_PAYLOAD,
            "title": "Synthetic out-of-scope project",
            "district_id": "22222222-2222-2222-2222-000000000002",
            "block_id": None,
            "panchayat_id": None,
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_create_project_rejects_a_block_from_another_district(
    api_client, auth_headers
) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={
            **PROJECT_PAYLOAD,
            "title": "Synthetic mismatched block",
            "block_id": "33333333-3333-3333-3333-000000000002",
        },
    )
    assert response.status_code == 422, response.text
    assert "block does not belong" in response.json()["error"]["message"].lower()


def test_create_project_rejects_unknown_district(api_client, auth_headers) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_ADMIN),
        json={
            **PROJECT_PAYLOAD,
            "title": "Synthetic unknown district",
            "district_id": str(uuid.uuid4()),
            "block_id": None,
            "panchayat_id": None,
        },
    )
    assert response.status_code == 422, response.text
    assert "unknown district" in response.json()["error"]["message"].lower()


def test_create_project_requires_a_block_when_a_panchayat_is_given(
    api_client, auth_headers
) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={
            **PROJECT_PAYLOAD,
            "title": "Synthetic orphan panchayat",
            "block_id": None,
            "panchayat_id": PANCHAYAT_KK1,
        },
    )
    assert response.status_code == 422, response.text
    assert "must also name its block" in response.json()["error"]["message"].lower()


def test_create_project_rejects_budget_above_estimated_cost(
    api_client, auth_headers
) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={
            **PROJECT_PAYLOAD,
            "title": "Synthetic over-budget project",
            "estimated_cost": "50000.00",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_create_project_rejects_duplicate_code(api_client, auth_headers) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={**PROJECT_PAYLOAD, "title": "Synthetic duplicate code", "code": "KK/SYN/2026/001"},
    )
    assert response.status_code == 422
    assert "already exists" in response.json()["error"]["message"]


def test_auditor_cannot_create_projects(api_client, auth_headers) -> None:
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_AUDITOR),
        json={**PROJECT_PAYLOAD, "title": "Synthetic auditor attempt"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_update_project_records_a_transition(
    api_client, auth_headers, admin, created_project
) -> None:
    response = api_client.patch(
        f"/api/v1/projects/{created_project['id']}",
        headers=auth_headers(USER_DISTRICT),
        json={"title": "Synthetic updated title", "status": "planning"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "Synthetic updated title"
    assert body["status"] == "planning"
    statuses = [entry["to_status"] for entry in body["status_history"]]
    assert statuses == ["draft", "planning"]

    history = admin.execute(
        "select from_status, to_status, changed_by from project_status_history "
        "where project_id = %s order by changed_at",
        (uuid.UUID(created_project["id"]),),
    ).fetchall()
    assert [(str(row[0]), str(row[1])) for row in history] == [
        ("None", "draft"),
        ("draft", "planning"),
    ]
    assert str(history[-1][2]) == USER_DISTRICT


def test_invalid_status_transition_is_rejected(api_client, auth_headers, created_project) -> None:
    response = api_client.patch(
        f"/api/v1/projects/{created_project['id']}",
        headers=auth_headers(USER_DISTRICT),
        json={"status": "compliance_review"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "unprocessable_entity"
    assert error["details"] == {"from": "draft", "to": "compliance_review"}


def test_project_in_non_editable_state_is_read_only(api_client, auth_headers) -> None:
    response = api_client.patch(
        f"/api/v1/projects/{PROJECT_KK}",
        headers=auth_headers(USER_DISTRICT),
        json={"title": "Synthetic attempt on a locked state"},
    )
    assert response.status_code == 422
    assert "read-only" in response.json()["error"]["message"]


def test_update_out_of_scope_project_is_not_found(api_client, auth_headers) -> None:
    response = api_client.patch(
        f"/api/v1/projects/{PROJECT_TVL}",
        headers=auth_headers(USER_DISTRICT),
        json={"title": "Synthetic cross-district edit"},
    )
    assert response.status_code == 404


def test_delete_requires_admin(api_client, auth_headers, created_project) -> None:
    denied = api_client.delete(
        f"/api/v1/projects/{created_project['id']}", headers=auth_headers(USER_DISTRICT)
    )
    assert denied.status_code == 403

    deleted = api_client.delete(
        f"/api/v1/projects/{created_project['id']}", headers=auth_headers(USER_ADMIN)
    )
    assert deleted.status_code == 204

    missing = api_client.get(
        f"/api/v1/projects/{created_project['id']}", headers=auth_headers(USER_ADMIN)
    )
    assert missing.status_code == 404


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"sort": "password_hash"},
        {"status": "not-a-status"},
    ],
)
def test_list_rejects_invalid_query_parameters(api_client, auth_headers, params) -> None:
    response = api_client.get(
        "/api/v1/projects", headers=auth_headers(USER_DISTRICT), params=params
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_missing_project_returns_not_found(api_client, auth_headers) -> None:
    response = api_client.get(
        f"/api/v1/projects/{uuid.uuid4()}", headers=auth_headers(USER_DISTRICT)
    )
    assert response.status_code == 404
