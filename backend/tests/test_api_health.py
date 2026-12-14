"""Foundation tests for the FastAPI shell.

These tests do not require PostgreSQL: liveness must be provable before the
database-backed API exists.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import AppSettings
from app.main import API_TITLE, create_app

ALLOWED_ORIGIN = "http://localhost:5173"


def _client(**overrides: object) -> TestClient:
    settings = AppSettings(app_env="test", _env_file=None, **overrides)
    return TestClient(create_app(web_settings=settings))


def test_root_health_returns_service_identity() -> None:
    response = _client().get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "schemewise-api",
        "version": "0.1.0",
        "environment": "test",
    }


def test_versioned_health_is_documented() -> None:
    client = _client()
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == API_TITLE
    assert "/api/v1/health" in schema["paths"]
    assert "/health" not in schema["paths"]


def test_health_does_not_expose_configuration_secrets() -> None:
    response = _client().get("/api/v1/health")

    assert set(response.json()) == {"status", "service", "version", "environment"}
    body = response.text.lower()
    for forbidden in ("database", "secret", "supabase", "password", "gemini"):
        assert forbidden not in body


def test_responses_carry_baseline_security_headers() -> None:
    response = _client().get("/api/v1/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["permissions-policy"]
    assert response.headers["cache-control"] == "no-store"


def test_cors_preflight_also_carries_security_headers() -> None:
    response = _client(frontend_origin=ALLOWED_ORIGIN).options(
        "/api/v1/health",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["x-content-type-options"] == "nosniff"


def test_cors_allows_configured_origin() -> None:
    response = _client(frontend_origin=ALLOWED_ORIGIN).get(
        "/api/v1/health", headers={"Origin": ALLOWED_ORIGIN}
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_rejects_unconfigured_origin() -> None:
    response = _client(frontend_origin=ALLOWED_ORIGIN).get(
        "/api/v1/health", headers={"Origin": "https://untrusted.example"}
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_cors_accepts_each_configured_origin_in_a_list() -> None:
    origins = f"{ALLOWED_ORIGIN},http://127.0.0.1:5173"
    client = _client(frontend_origin=origins)

    for origin in origins.split(","):
        response = client.get("/api/v1/health", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin


def test_wildcard_cors_origin_is_rejected() -> None:
    try:
        AppSettings(frontend_origin="*", _env_file=None)
    except ValidationError as exc:
        assert "wildcard" in str(exc).lower()
    else:  # pragma: no cover - explicit failure is clearer than an assertion
        raise AssertionError("wildcard CORS origin must not be accepted")


def test_api_prefix_must_be_absolute_and_is_normalised() -> None:
    assert AppSettings(api_v1_prefix="/api/v1/", _env_file=None).api_v1_prefix == "/api/v1"

    try:
        AppSettings(api_v1_prefix="api/v1", _env_file=None)
    except ValidationError as exc:
        assert "must start with" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("relative API prefix must not be accepted")
