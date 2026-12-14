"""Authentication and token-verification tests.

The API stack uses a fake identity provider, but authorization still runs
against real PostgreSQL rows and RLS. Token verification itself is tested with
real RSA signatures so algorithm, issuer, audience and role checks are proven.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from conftest import API_PASSWORD, USER_ADMIN, USER_AUDITOR, USER_DISTRICT
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.core.errors import AuthenticationError
from app.security.tokens import SupabaseTokenVerifier


def test_missing_bearer_token_is_rejected(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"
    assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_bearer_token_is_rejected(api_client: TestClient) -> None:
    response = api_client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["request_id"]


def test_me_returns_database_roles_and_scope(
    api_client: TestClient, auth_headers
) -> None:
    response = api_client.get("/api/v1/auth/me", headers=auth_headers(USER_DISTRICT))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "district@example.com"
    assert body["roles"][0]["role_code"] == "district_officer"
    assert body["roles"][0]["scope_type"] == "district"
    assert body["roles"][0]["scope_label"] == "Kanniyakumari"


def test_login_rejects_wrong_password(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/auth/login",
        json={"email": "district@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert "invalid" in response.json()["error"]["message"].lower()


def test_login_returns_profile_and_writes_audit_event(
    api_client: TestClient, admin
) -> None:
    response = api_client.post(
        "/api/v1/auth/login",
        json={"email": "district@example.com", "password": API_PASSWORD},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "district@example.com"

    count = admin.execute(
        "select count(*) from audit_events "
        "where action = 'auth.session_started' and actor_user_id = %s",
        (USER_DISTRICT,),
    ).fetchone()[0]
    assert count >= 1

    token = body["access_token"]
    me = api_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200


def test_logout_revokes_the_presented_session(
    api_client: TestClient, admin
) -> None:
    login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": API_PASSWORD},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    logout = api_client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200
    assert logout.json()["message"] == "Session ended"

    assert api_client.get("/api/v1/auth/me", headers=headers).status_code == 401
    count = admin.execute(
        "select count(*) from audit_events "
        "where action = 'auth.session_ended' and actor_user_id = %s",
        (USER_ADMIN,),
    ).fetchone()[0]
    assert count >= 1


def test_disabled_account_is_rejected(api_client: TestClient, auth_headers, admin) -> None:
    headers = auth_headers(USER_AUDITOR)
    admin.execute("update users set is_active = false where id = %s", (USER_AUDITOR,))
    admin.commit()
    try:
        response = api_client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401
        assert "disabled" in response.json()["error"]["message"].lower()
    finally:
        admin.execute("update users set is_active = true where id = %s", (USER_AUDITOR,))
        admin.commit()


def test_unprovisioned_subject_is_rejected(api_client: TestClient, auth_headers) -> None:
    response = api_client.get(
        "/api/v1/auth/me", headers=auth_headers(str(uuid.uuid4()))
    )
    assert response.status_code == 401
    assert "provisioned" in response.json()["error"]["message"].lower()


ISSUER = "https://test.supabase.co/auth/v1"


@pytest.fixture()
def rsa_verifier(api_settings, monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    verifier = SupabaseTokenVerifier(api_settings)
    monkeypatch.setattr(
        verifier._jwk_client,
        "get_signing_key_from_jwt",
        lambda _token: SimpleNamespace(key=private_key.public_key()),
    )
    return verifier, private_key


def _claims(role: str = "authenticated", **overrides):
    payload = {
        "sub": str(uuid.uuid4()),
        "aud": "authenticated",
        "iss": ISSUER,
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "role": role,
        "email": "officer@example.com",
    }
    payload.update(overrides)
    return payload


def test_real_rsa_token_is_verified(rsa_verifier) -> None:
    verifier, private_key = rsa_verifier
    claims = _claims()
    token = jwt.encode(claims, private_key, algorithm="RS256")
    result = verifier.verify(token)
    assert str(result.subject) == claims["sub"]
    assert result.role == "authenticated"


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "another-audience"},
        {"iss": "https://attacker.example/auth/v1"},
        {"role": "service_role"},
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},
    ],
)
def test_invalid_claim_sets_are_rejected(rsa_verifier, overrides) -> None:
    verifier, private_key = rsa_verifier
    token = jwt.encode(_claims(**overrides), private_key, algorithm="RS256")
    with pytest.raises(AuthenticationError):
        verifier.verify(token)


def test_malformed_token_is_rejected(api_settings) -> None:
    verifier = SupabaseTokenVerifier(api_settings)
    with pytest.raises(AuthenticationError):
        verifier.verify("only.two")
