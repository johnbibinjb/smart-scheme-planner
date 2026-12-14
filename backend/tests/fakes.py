"""Deterministic, network-free auth doubles for API tests.

Real token verification and Supabase Auth calls are proven separately where a
project is available; these doubles let the API suite exercise authorization,
RLS propagation and audit behaviour without a live identity provider.
"""

from __future__ import annotations

import uuid

from app.core.errors import AuthenticationError
from app.security.tokens import TokenClaims
from app.services.auth import SupabaseSession


class FakeTokenVerifier:
    def __init__(self) -> None:
        self._tokens: dict[str, TokenClaims] = {}

    def issue(self, user_id: str, *, email: str | None = None) -> str:
        token = f"test-token-{uuid.uuid4().hex}"
        self._tokens[token] = TokenClaims(
            subject=uuid.UUID(user_id),
            email=email,
            role="authenticated",
            issuer="https://test.supabase.co/auth/v1",
            audience="authenticated",
            expires_at=4_102_444_800,
        )
        return token

    def revoke(self, token: str) -> None:
        self._tokens.pop(token, None)

    def verify(self, token: str) -> TokenClaims:
        claims = self._tokens.get(token)
        if claims is None:
            raise AuthenticationError("Invalid or expired access token")
        return claims


class FakeSupabaseAuthClient:
    """Maps synthetic credentials to tokens issued by the shared verifier."""

    def __init__(self, verifier: FakeTokenVerifier) -> None:
        self._verifier = verifier
        self._passwords: dict[str, tuple[str, str, str | None]] = {}
        self._sessions: dict[str, str] = {}

    def register(self, email: str, password: str, user_id: str) -> None:
        self._passwords[email] = (password, user_id, email)

    def login(self, email: str, password: str) -> SupabaseSession:
        record = self._passwords.get(email)
        if record is None or record[0] != password:
            raise AuthenticationError("Invalid email or password")
        token = self._verifier.issue(record[1], email=email)
        self._sessions[token] = email
        return SupabaseSession(
            access_token=token,
            refresh_token="test-refresh-token",
            expires_in=3600,
            token_type="bearer",
        )

    def logout(self, access_token: str) -> None:
        if access_token not in self._sessions:
            raise AuthenticationError("The session is no longer valid")
        self._sessions.pop(access_token, None)
        self._verifier.revoke(access_token)
