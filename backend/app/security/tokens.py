"""Supabase access-token verification.

Only asymmetric algorithms are accepted. The signing key is resolved from the
project JWKS endpoint; ``SUPABASE_JWT_SECRET`` style shared-secret verification
is deliberately unsupported.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Protocol

import jwt
from fastapi import Request

from app.core.config import Settings
from app.core.errors import AuthenticationError, ServiceUnavailable

logger = logging.getLogger("schemewise.auth")

ALLOWED_ALGORITHMS = ("RS256", "ES256", "EdDSA")


class TokenVerificationError(AuthenticationError):
    code = "invalid_token"

    def __init__(self, message: str = "Invalid or expired access token") -> None:
        super().__init__(message)


@dataclass(frozen=True)
class TokenClaims:
    subject: uuid.UUID
    email: str | None
    role: str
    issuer: str
    audience: str
    expires_at: int
    session_id: str | None = None


class TokenVerifier(Protocol):
    def verify(self, token: str) -> TokenClaims: ...


class SupabaseTokenVerifier:
    def __init__(self, settings: Settings) -> None:
        if not settings.auth_configured:
            raise ServiceUnavailable(
                "Supabase authentication is not configured",
                code="auth_not_configured",
            )
        self._settings = settings
        self._jwk_client = jwt.PyJWKClient(
            settings.supabase_jwks_url,
            cache_keys=True,
            lifespan=300,
        )

    def verify(self, token: str) -> TokenClaims:
        if not token or token.count(".") != 2:
            raise TokenVerificationError()

        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(ALLOWED_ALGORITHMS),
                audience=self._settings.jwt_audience,
                issuer=self._settings.issuer,
                options={
                    "require": ["exp", "sub", "aud", "iss", "role"],
                    "verify_exp": True,
                    "verify_aud": True,
                    "verify_iss": True,
                },
            )
        except jwt.PyJWTError as exc:
            logger.info("token verification failed: %s", type(exc).__name__)
            raise TokenVerificationError() from exc
        except Exception as exc:  # JWKS fetch/network failure must fail closed
            logger.warning("JWKS lookup failed: %s", type(exc).__name__)
            raise ServiceUnavailable(
                "The authentication provider is temporarily unavailable",
                code="auth_provider_unavailable",
            ) from exc

        role = payload.get("role")
        if role != "authenticated":
            # Service-role or anon tokens must never act as an officer.
            raise TokenVerificationError()

        try:
            subject = uuid.UUID(str(payload["sub"]))
        except (ValueError, TypeError, KeyError) as exc:
            raise TokenVerificationError() from exc

        email = payload.get("email")
        return TokenClaims(
            subject=subject,
            email=str(email) if email else None,
            role=role,
            issuer=str(payload["iss"]),
            audience=str(payload["aud"]),
            expires_at=int(payload["exp"]),
            session_id=payload.get("session_id"),
        )


def get_token_verifier(request: Request) -> TokenVerifier:
    verifier = getattr(request.app.state, "token_verifier", None)
    if verifier is not None:
        return verifier

    settings: Settings | None = getattr(request.app.state, "settings", None)
    if settings is None:
        raise ServiceUnavailable(
            "Authentication is not configured", code="auth_not_configured"
        )
    verifier = SupabaseTokenVerifier(settings)
    request.app.state.token_verifier = verifier
    return verifier
