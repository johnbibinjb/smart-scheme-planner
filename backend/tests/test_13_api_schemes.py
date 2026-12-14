"""Scheme catalogue: verified/effective selection and evidence metadata."""

from __future__ import annotations

import uuid

from conftest import (
    SCHEME,
    SCHEME_B,
    SCHEME_C,
    USER_AUDITOR,
    USER_BLOCK_TVL,
    USER_DISTRICT,
)


def test_list_returns_only_the_current_verified_version(api_client, auth_headers) -> None:
    response = api_client.get("/api/v1/schemes", headers=auth_headers(USER_DISTRICT))
    assert response.status_code == 200, response.text
    items = {item["id"]: item for item in response.json()["items"]}
    assert set(items) == {SCHEME, SCHEME_B, SCHEME_C}
    item = items[SCHEME]
    assert item["code"] == "SYN-TEST-01"
    # The draft version 2 is never exposed; version 3 is the current verified one.
    assert item["version"]["version_no"] == 3
    assert item["version"]["verification_status"] == "verified"
    assert item["version"]["is_synthetic"] is True
    assert item["version"]["source"]["is_synthetic"] is True
    assert items[SCHEME_B]["version"]["version_no"] == 1


def test_effective_on_selects_the_version_valid_at_that_date(
    api_client, auth_headers
) -> None:
    response = api_client.get(
        "/api/v1/schemes",
        headers=auth_headers(USER_DISTRICT),
        params={"effective_on": "2026-05-01"},
    )
    assert response.status_code == 200
    items = {item["id"]: item for item in response.json()["items"]}
    assert items[SCHEME]["version"]["version_no"] == 1


def test_no_verified_version_before_effectivity_returns_an_empty_catalogue(
    api_client, auth_headers
) -> None:
    listing = api_client.get(
        "/api/v1/schemes",
        headers=auth_headers(USER_DISTRICT),
        params={"effective_on": "2026-03-31"},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 0

    detail = api_client.get(
        f"/api/v1/schemes/{SCHEME}",
        headers=auth_headers(USER_DISTRICT),
        params={"effective_on": "2026-03-31"},
    )
    assert detail.status_code == 404
    assert "verified" in detail.json()["error"]["message"].lower()


def test_scheme_detail_exposes_guideline_provenance(api_client, auth_headers) -> None:
    response = api_client.get(
        f"/api/v1/schemes/{SCHEME}",
        headers=auth_headers(USER_DISTRICT),
        params={"effective_on": "2026-05-01"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["version"]["version_no"] == 1
    assert body["guideline_documents"][0]["title"] == "[SYNTHETIC] Test Guideline v1"
    assert body["guideline_documents"][0]["verification_status"] == "verified"
    assert body["sponsoring_department_id"] == "11111111-1111-1111-1111-000000000001"

    # The draft version is never exposed as a fallback.
    assert body["version"]["verification_status"] == "verified"


def test_search_and_filters(api_client, auth_headers) -> None:
    headers = auth_headers(USER_BLOCK_TVL)
    matched = api_client.get(
        "/api/v1/schemes", headers=headers, params={"search": "SYNTHETIC"}
    )
    assert matched.status_code == 200
    assert matched.json()["total"] == 3

    missing = api_client.get(
        "/api/v1/schemes", headers=headers, params={"search": "does-not-exist"}
    )
    assert missing.json()["total"] == 0

    state = api_client.get("/api/v1/schemes", headers=headers, params={"level": "state"})
    assert state.json()["total"] == 3

    central = api_client.get(
        "/api/v1/schemes", headers=headers, params={"level": "central"}
    )
    assert central.json()["total"] == 0

    department = api_client.get(
        "/api/v1/schemes",
        headers=headers,
        params={"department_id": "11111111-1111-1111-1111-000000000001"},
    )
    assert department.json()["total"] == 3

    category = api_client.get(
        "/api/v1/schemes", headers=headers, params={"category": "no-such-category"}
    )
    assert category.json()["total"] == 0


def test_categories_endpoint_returns_the_catalogue_categories(
    api_client, auth_headers
) -> None:
    response = api_client.get(
        "/api/v1/schemes/categories", headers=auth_headers(USER_AUDITOR)
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_unknown_scheme_returns_not_found(api_client, auth_headers) -> None:
    response = api_client.get(
        f"/api/v1/schemes/{uuid.uuid4()}", headers=auth_headers(USER_DISTRICT)
    )
    assert response.status_code == 404


def test_invalid_catalogue_queries_are_rejected(api_client, auth_headers) -> None:
    headers = auth_headers(USER_DISTRICT)
    assert (
        api_client.get(
            "/api/v1/schemes", headers=headers, params={"effective_on": "not-a-date"}
        ).status_code
        == 422
    )
    assert (
        api_client.get(
            "/api/v1/schemes", headers=headers, params={"level": "galactic"}
        ).status_code
        == 422
    )
    assert (
        api_client.get(
            "/api/v1/schemes", headers=headers, params={"page_size": 1000}
        ).status_code
        == 422
    )


def test_scheme_endpoints_require_authentication(api_client) -> None:
    assert api_client.get("/api/v1/schemes").status_code == 401
