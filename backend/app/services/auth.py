"""Supabase Auth client and backend login orchestration.

Credentials never reach our database or logs. A successful login is audited with
no token material; the issued token is verified again before any profile is
returned.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from fastapi import Request
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import (
    AppError,
    AuthenticationError,
    PermissionDenied,
    ServiceUnavailable,
)
from app.database.session import set_session_identity
from app.repositories.audit import AuditRepository
from app.repositories.users import UserRepository
from app.schemas.auth import LoginResponse, MeResponse, RoleGrantResponse
from app.security.principal import Principal
from app.security.tokens import TokenVerifier


class RateLimited(AppError):
    status_code = 429
    code = "too_many_requests"


@dataclass(frozen=True)
class SupabaseSession:
    access_token: str
    refresh_token: str | None
    expires_in: int
    token_type: str


class SupabaseAuthClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float | None = None,
    ) -> None:
        if not settings.supabase_url or not settings.supabase_anon_key:
            raise ServiceUnavailable(
                "Supabase authentication is not configured",
                code="auth_not_configured",
            )
        self._client = httpx.Client(
            base_url=settings.supabase_url,
            headers={
                "apikey": settings.supabase_anon_key,
                "Content-Type": "application/json",
            },
            timeout=timeout or settings.auth_timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def login(self, email: str, password: str) -> SupabaseSession:
        try:
            response = self._client.post(
                "/auth/v1/token",
                params={"grant_type": "password"},
                json={"email": email, "password": password},
            )
        except httpx.HTTPError as exc:
            raise ServiceUnavailable(
                "The authentication provider is temporarily unavailable",
                code="auth_provider_unavailable",
            ) from exc

        if response.status_code in (400, 401):
            raise AuthenticationError("Invalid email or password")
        if response.status_code == 429:
            raise RateLimited("Too many sign-in attempts; try again later")
        if response.status_code >= 500:
            raise ServiceUnavailable(
                "The authentication provider is temporarily unavailable",
                code="auth_provider_unavailable",
            )
        if response.status_code != 200:
            raise ServiceUnavailable(
                "The authentication provider rejected the sign-in request",
                code="auth_provider_error",
            )

        payload = response.json()
        access_token = payload.get("access_token")
        if not access_token:
            raise ServiceUnavailable(
                "The authentication provider returned an invalid session",
                code="auth_provider_error",
            )
        return SupabaseSession(
            access_token=str(access_token),
            refresh_token=payload.get("refresh_token"),
            expires_in=int(payload.get("expires_in") or 0),
            token_type=str(payload.get("token_type") or "bearer"),
        )

    def logout(self, access_token: str) -> None:
        try:
            response = self._client.post(
                "/auth/v1/logout",
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError as exc:
            raise ServiceUnavailable(
                "The authentication provider is temporarily unavailable",
                code="auth_provider_unavailable",
            ) from exc
        if response.status_code in (401, 403):
            raise AuthenticationError("The session is no longer valid")
        if response.status_code >= 500:
            raise ServiceUnavailable(
                "The authentication provider is temporarily unavailable",
                code="auth_provider_unavailable",
            )
        if response.status_code not in (200, 204):
            raise ServiceUnavailable(
                "The authentication provider could not end the session",
                code="auth_provider_error",
            )


def get_supabase_auth_client(request: Request) -> SupabaseAuthClient:
    """Return the configured auth client.

    Tests inject a fake on ``app.state.supabase_auth_client``. In production the
    client is created once per application and closed during shutdown.
    """

    injected = getattr(request.app.state, "supabase_auth_client", None)
    if injected is not None:
        return injected
    existing = getattr(request.app.state, "owned_auth_client", None)
    if existing is not None:
        return existing
    settings: Settings | None = getattr(request.app.state, "settings", None)
    if settings is None:
        raise ServiceUnavailable(
            "Authentication is not configured", code="auth_not_configured"
        )
    client = SupabaseAuthClient(settings)
    request.app.state.owned_auth_client = client
    return client


def me_response(principal: Principal) -> MeResponse:
    return MeResponse(
        id=principal.user_id,
        email=principal.email,
        full_name=principal.full_name,
        is_active=principal.is_active,
        roles=[
            RoleGrantResponse(
                role_code=grant.role_code,
                role_name=grant.role_name,
                scope_type=grant.scope_type,
                scope_label=grant.scope_label,
                district_id=grant.district_id,
                block_id=grant.block_id,
                panchayat_id=grant.panchayat_id,
            )
            for grant in principal.grants
        ],
        department_id=principal.department_id,
        department_name=principal.department_name,
        designation=principal.designation,
        employee_code=principal.employee_code,
        last_sign_in_at=principal.last_sign_in_at,
    )


class AuthService:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def login(
        self,
        *,
        settings: Settings,
        client: SupabaseAuthClient,
        verifier: TokenVerifier,
        email: str,
        password: str,
        request_id: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> LoginResponse:
        session = client.login(email, password)

        # Verify the token before touching the application database. This also
        # prevents an auth-provider response from being trusted blindly.
        try:
            claims = verifier.verify(session.access_token)
        except AuthenticationError:
            raise ServiceUnavailable(
                "The authentication provider issued an unusable session",
                code="auth_provider_error",
            ) from None

        db = self._session_factory()
        try:
            set_session_identity(db, user_id=str(claims.subject), app_env=settings.app_env)
            user = UserRepository(db).get_for_auth(claims.subject)
            if user is None:
                raise PermissionDenied(
                    "Your account has not been provisioned in SchemeWise AI. "
                    "Contact an administrator."
                )
            if not user.is_active:
                raise AuthenticationError("This account is disabled")

            now = datetime.now(UTC)
            user.last_sign_in_at = now
            user.profile_synced_at = now
            AuditRepository(db).record(
                action="auth.session_started",
                actor_user_id=user.id,
                entity_type="user",
                entity_id=user.id,
                after={"provider": "supabase"},
                request_id=request_id,
                ip_address=client_ip,
                user_agent=user_agent,
            )
            principal = Principal.from_user(user, token_expires_at=claims.expires_at)
            response = LoginResponse(
                access_token=session.access_token,
                refresh_token=session.refresh_token,
                token_type=session.token_type,
                expires_in=session.expires_in,
                user=me_response(principal),
            )
            db.commit()
            return response
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
