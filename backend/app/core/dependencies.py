"""FastAPI dependencies: database session, verified principal, capabilities."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AuthenticationError, PermissionDenied, ServiceUnavailable
from app.database.session import set_session_identity
from app.repositories.users import UserRepository
from app.security.principal import Principal
from app.security.tokens import TokenClaims, TokenVerifier, get_token_verifier

bearer_scheme = HTTPBearer(auto_error=False, description="Supabase access token")


@dataclass
class AuthContext:
    principal: Principal
    session: Session
    claims: TokenClaims
    # Retained only so /auth/logout can revoke the presented session. It is
    # never logged, cached, or persisted by this application.
    access_token: str
    request_id: str | None
    client_ip: str | None
    user_agent: str | None


def get_app_settings(request: Request) -> Settings:
    settings: Settings | None = getattr(request.app.state, "settings", None)
    if settings is None:
        raise ServiceUnavailable("The application is not configured", code="not_configured")
    return settings


def get_session_factory(request: Request) -> sessionmaker[Session]:
    factory: sessionmaker[Session] | None = getattr(request.app.state, "session_factory", None)
    if factory is None:
        raise ServiceUnavailable(
            "The database is not configured", code="database_not_configured"
        )
    return factory


def get_auth_context(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    settings: Annotated[Settings, Depends(get_app_settings)],
):
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError()

    # Token verification happens before a database connection is acquired, so
    # an invalid/expired token cannot run any repository query (ADR-0001 A2).
    claims = verifier.verify(credentials.credentials)

    session = session_factory()
    try:
        set_session_identity(
            session,
            user_id=str(claims.subject),
            app_env=settings.app_env,
            write_context="request",
        )
        user = UserRepository(session).get_for_auth(claims.subject)
        if user is None:
            raise AuthenticationError("The account is not provisioned in SchemeWise AI")
        if not user.is_active:
            raise AuthenticationError("This account is disabled")

        principal = Principal.from_user(user, token_expires_at=claims.expires_at)
        context = AuthContext(
            principal=principal,
            session=session,
            claims=claims,
            access_token=credentials.credentials,
            request_id=getattr(request.state, "request_id", None),
            client_ip=getattr(request.state, "client_ip", None),
            user_agent=getattr(request.state, "user_agent", None),
        )
        yield context
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]


def get_current_principal(context: CurrentAuth) -> Principal:
    return context.principal


CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]


def require_capability(capability: str) -> Callable[..., Principal]:
    def dependency(principal: CurrentPrincipal) -> Principal:
        if not principal.has_capability(capability):
            raise PermissionDenied(
                "Your role does not permit this action",
                details={"required_capability": capability},
            )
        return principal

    return dependency
