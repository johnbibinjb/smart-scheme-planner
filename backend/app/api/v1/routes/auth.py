"""Authentication routes: sign in, current profile and sign out."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.dependencies import (
    CurrentAuth,
    get_app_settings,
    get_session_factory,
)
from app.repositories.audit import AuditRepository
from app.schemas.auth import LoginRequest, LoginResponse, LogoutResponse, MeResponse
from app.security.tokens import TokenVerifier, get_token_verifier
from app.services.auth import (
    AuthService,
    SupabaseAuthClient,
    get_supabase_auth_client,
    me_response,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Sign in with a provisioned government account",
    description=(
        "Exchanges email and password with Supabase Auth, verifies the issued "
        "access token, and returns the officer profile with database-backed roles. "
        "No password material is stored or logged by SchemeWise AI."
    ),
    responses={
        401: {"description": "Invalid credentials or unprovisioned/disabled account"},
        429: {"description": "Too many sign-in attempts"},
        503: {"description": "Authentication provider unavailable"},
    },
)
def login(
    payload: LoginRequest,
    request: Request,
    client: Annotated[SupabaseAuthClient, Depends(get_supabase_auth_client)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> LoginResponse:
    service = AuthService(session_factory)
    return service.login(
        settings=settings,
        client=client,
        verifier=verifier,
        email=str(payload.email),
        password=payload.password,
        request_id=getattr(request.state, "request_id", None),
        client_ip=getattr(request.state, "client_ip", None),
        user_agent=getattr(request.state, "user_agent", None),
    )


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Current officer profile and role grants",
    description="Roles and geographic scope are loaded from the database, not from token metadata.",
)
def me(context: CurrentAuth) -> MeResponse:
    return me_response(context.principal)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="End the current session",
    description=(
        "Revokes the Supabase session and appends an audit event. A caller without "
        "a valid token is rejected before revocation is attempted."
    ),
)
def logout(
    context: CurrentAuth,
    client: Annotated[SupabaseAuthClient, Depends(get_supabase_auth_client)],
) -> LogoutResponse:
    client.logout(context.access_token)
    AuditRepository(context.session).record(
        action="auth.session_ended",
        actor_user_id=context.principal.user_id,
        entity_type="user",
        entity_id=context.principal.user_id,
        after={"provider": "supabase"},
        request_id=context.request_id,
        ip_address=context.client_ip,
        user_agent=context.user_agent,
    )
    return LogoutResponse()
