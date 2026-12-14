"""Phase 3 dependency reads: reference data, project documents, assessment history."""

from __future__ import annotations

from conftest import (
    ASSESSMENT_RUN,
    DEPT_DRDA,
    DISTRICT_KK,
    DISTRICT_TVL,
    PROJECT_DOC,
    PROJECT_KK,
    PROJECT_TVL,
    USER_BLOCK_TVL,
    USER_DISTRICT,
)


def test_reference_data_populates_project_forms(api_client, auth_headers) -> None:
    response = api_client.get("/api/v1/reference", headers=auth_headers(USER_DISTRICT))
    assert response.status_code == 200, response.text
    body = response.json()

    districts = {item["id"]: item for item in body["districts"]}
    assert DISTRICT_KK in districts
    assert DISTRICT_TVL in districts
    assert districts[DISTRICT_KK]["state_code"] == "TN"
    assert districts[DISTRICT_KK]["blocks"]
    assert districts[DISTRICT_KK]["blocks"][0]["panchayats"]

    departments = {item["id"]: item for item in body["departments"]}
    assert DEPT_DRDA in departments
    assert departments[DEPT_DRDA]["govt_level"] in {"state", "district"}


def test_reference_data_requires_authentication(api_client) -> None:
    assert api_client.get("/api/v1/reference").status_code == 401


def test_project_documents_are_listed_for_authorized_scope(
    api_client, auth_headers
) -> None:
    response = api_client.get(
        f"/api/v1/projects/{PROJECT_KK}/documents",
        headers=auth_headers(USER_DISTRICT),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["id"] for item in body] == [PROJECT_DOC]
    assert body[0]["download_url"].endswith(f"/documents/{PROJECT_DOC}/content")
    assert "storage_path" not in body[0]


def test_project_documents_list_is_scoped(api_client, auth_headers) -> None:
    headers = auth_headers(USER_BLOCK_TVL)
    assert (
        api_client.get(
            f"/api/v1/projects/{PROJECT_KK}/documents", headers=headers
        ).status_code
        == 404
    )
    assert (
        api_client.get(
            f"/api/v1/projects/{PROJECT_TVL}/documents", headers=headers
        ).status_code
        == 200
    )


def test_assessment_history_is_scoped_and_filterable(api_client, auth_headers) -> None:
    response = api_client.get(
        "/api/v1/compliance/assessments",
        headers=auth_headers(USER_DISTRICT),
        params={"project_id": PROJECT_KK},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == ASSESSMENT_RUN
    assert item["project_title"]
    assert item["scheme_code"] == "SYN-TEST-01"
    assert item["scheme_version_no"] == 1
    assert item["status"] == "completed"

    completed = api_client.get(
        "/api/v1/compliance/assessments",
        headers=auth_headers(USER_DISTRICT),
        params={"status": "completed"},
    )
    assert completed.status_code == 200
    assert completed.json()["total"] == 1

    queued = api_client.get(
        "/api/v1/compliance/assessments",
        headers=auth_headers(USER_DISTRICT),
        params={"status": "queued"},
    )
    assert queued.status_code == 200
    assert queued.json()["total"] == 0

    out_of_scope = api_client.get(
        "/api/v1/compliance/assessments",
        headers=auth_headers(USER_BLOCK_TVL),
        params={"project_id": PROJECT_KK},
    )
    assert out_of_scope.status_code == 200
    assert out_of_scope.json()["total"] == 0


def test_assessment_history_rejects_invalid_queries(api_client, auth_headers) -> None:
    headers = auth_headers(USER_DISTRICT)
    assert (
        api_client.get(
            "/api/v1/compliance/assessments",
            headers=headers,
            params={"status": "not-a-status"},
        ).status_code
        == 422
    )
    assert (
        api_client.get(
            "/api/v1/compliance/assessments",
            headers=headers,
            params={"page_size": 1000},
        ).status_code
        == 422
    )


def test_assessment_history_requires_authentication(api_client) -> None:
    assert api_client.get("/api/v1/compliance/assessments").status_code == 401
