# ADR-0001 — Authentication, token lifecycle, and RLS identity propagation

- **Status:** **Accepted — Option A (Supabase Auth)**
- **Date:** 2026-12-10 (decided), amendment of the same date
- **Phase:** 1
- **Affects:** `users` schema, every route dependency, every repository, all RLS policies

## Context

`AGENTS.md` requires secure authentication with role-based authorization, a
`users`/`roles`/`departments` domain, tested RLS, and short-lived signed URLs for
documents. It names Supabase as the database and lists `SUPABASE_URL`,
`SUPABASE_ANON_KEY` and a server-only `SUPABASE_SERVICE_ROLE_KEY`.

The choice decides where passwords live, what the JWT contains, and how a
PostgreSQL session learns who the caller is.

## Options considered

### Option A — Supabase Auth as identity provider (ACCEPTED)

- Supabase Auth (`auth.users`) holds credentials. Our `public.users` row is
  keyed by the same UUID as the JWT `sub`, so no mapping table is needed.
- Frontend authenticates via Supabase (email + password now, MFA later) and
  sends the Supabase access token to the backend as a bearer token.
- Backend verifies the token with the **JWKS** endpoint
  (`https://<project>.supabase.co/auth/v1/.well-known/jwks.json`), checking
  signature, `exp`, `iss`, `aud` and `role`, and caches the signing keys.
- Roles and scopes are **never** read from the token. They are loaded per
  request from `user_roles`, so revoking a role takes effect immediately.
- `auth.users` deletion/ban is mirrored to our `users.is_active` by a check on
  first request (and a manual admin action in Phase 2).

**Pros:** managed credential storage, verified email, password reset, MFA
available, no credential-handling code of our own; aligns with the stated stack.

**Cons:** login requires network access to Supabase (mitigation in §6);
user lifecycle exists in two places (`auth.users` and `public.users`) and must be
reconciled by a documented rule: **Supabase owns identity, `public.users` owns
authorisation**.

### Option B — Backend-issued credentials (rejected)

Argon2id + self-issued JWT + rotating refresh tokens. Rejected as the primary
path because it makes us responsible for credential handling with no capability
Supabase does not already provide. Retained in §6 as the offline fallback lever
if the venue network cannot reach Supabase at all.

### Rejected — trusting client-supplied role or user id

Makes every authorization claim unverifiable and defeats RLS.

## Decision

**Option A.** Rules that follow and are binding on the implementation:

1. `public.users.id = auth.users.id` (the JWT `sub`). `email` is mirrored and is
   `UNIQUE`, case-insensitive.
2. `users` holds **no** password material, no reset token, no login counter.
   Those are Supabase's.
3. `SUPABASE_SERVICE_ROLE_KEY` is used **only** by migrations and explicitly
   labelled ingestion jobs. It never appears in a request path, never in the
   frontend, never in `VITE_*` variables.
4. The token's `app_metadata`/`user_metadata` is treated as **informational
   only**. Authorisation comes from `user_roles`.
5. The frontend refreshes tokens via the Supabase client; on `401` from our API
   it refreshes once and replays the request once, then routes to login. It
   never retries in a loop.
6. Every successful session bootstrap writes an `audit_events` row
   (`action = 'auth.session_started'`) with the `request_id`; no token, secret
   or password value is ever written to `before`/`after`.

## RLS identity propagation

Our DB access does not go through PostgREST, so `auth.uid()` is not populated by
default. Consequently:

- Runtime connection: SQLAlchemy as a `LOGIN` role that is a member of `sw_app`
  and has **no** `BYPASSRLS`.
- Per-request transaction:
  `SET LOCAL app.user_id = '<sub>'; SET LOCAL app.role_codes = '...';`
  (`SET LOCAL` is transaction-scoped and safe under PgBouncer transaction
  pooling.)
- Policy helper `app.current_user_id()` returns
  `coalesce(nullif(current_setting('app.user_id', true), '')::uuid, auth.uid())`
  so that the **same policies** work for our SQLAlchemy path and for any direct
  Supabase/PostgREST access. One policy dialect, not two.
- An unset claim matches nothing: a forgotten `SET LOCAL` fails **closed**
  (0 rows), never open.

## Consequences

Positive:
- No credential storage, hashing, rotation or reset logic in our codebase.
- MFA and email verification are available without new work.
- Authorization remains ours and is enforced twice (service layer + RLS).
- `check_results` writes stay attributable to the evaluator, not a browser.

Negative / accepted:
- Two sources of identity; a deleted Supabase user with an active 1-hour token
  could still reach our API until the token expires. Mitigation: `is_active`
  check per request plus short access-token lifetime (Supabase default 1 h;
  configure 15 min if the plan allows).
- Network dependency at demo time.

## 6. Demo-time network risk and the fallback lever

If Supabase Auth is unreachable at the venue:

1. Pre-authenticate the demo session before judging and keep the tab open;
   refreshed tokens remain valid for the session.
2. `AuthProvider` is an interface with one implemented provider
   (`SupabaseAuthProvider`). A local fallback (`LocalAuthProvider`, self-issued
   JWT) is **reserved but not implemented** in Phase 2; `ALLOW_LOCAL_AUTH` exists
   only as a fail-closed guard and production refuses to start when it is true.
   No local password is stored anywhere.

   > Phase 2 status: no local authenticator exists. If the fallback is needed for
   > a demo, it must be implemented and tested as a separate, reviewed change —
   > never by silently disabling token verification.
3. Choosing the fallback at the venue is a documented decision, not a silent
   switch; the UI banner states which provider is in use.

## 7. Verification required (Phase 2 gate)

| # | Test |
|---|---|
| A1 | Token from a different Supabase project (wrong `aud`/`iss`) is rejected |
| A2 | Expired token → `401`, and no repository query executes |
| A3 | Role revoked in `user_roles` blocks the action on the **next** request without re-login |
| A4 | `is_active = false` blocks all requests even with a valid token |
| A5 | Service-role key is absent from the frontend bundle and from `VITE_*` vars (grep test in CI) |
| A6 | Session bootstrap writes one `auth.session_started` audit row with no token material |
| A7 | T1–T12 in `docs/database/rls.md` pass for a `sw_app` login role with `app.user_id` set from a verified `sub` |
| A8 | `app.current_user_id()` resolves identically via `SET LOCAL` and via `auth.uid()` in a Supabase-direct connection test |
| A9 | Backend refuses to start with `ALLOW_LOCAL_AUTH=true` when `APP_ENV=production` |
