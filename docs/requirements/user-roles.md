# User Roles and Authorization Model

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Companions: [`docs/database/rls.md`](../database/rls.md),
[`docs/architecture/adr/0001-auth-and-rls.md`](../architecture/adr/0001-auth-and-rls.md)

## 1. Identity versus authorization

| Concern | Owner | Stored where |
|---|---|---|
| Credentials, email verification, password reset, MFA | Supabase Auth | `auth.users` (Supabase) |
| Application profile, role grants, geographic scope | SchemeWise AI | `public.users`, `roles`, `user_roles`, `officer_profiles` |
| Per-request authorization | FastAPI service layer + PostgreSQL RLS | Loaded from `user_roles` on every request |

`public.users.id` is the same UUID as the Supabase `auth.users.id` and the JWT
`sub`. Roles are **never** read from token metadata. A role revocation therefore
takes effect on the next request, not after the token expires.

## 2. Human roles

The role codes are fixed by the `role_code` enum in the database:

| Role | Purpose | Default scope |
|---|---|---|
| `admin` | Platform administration, catalogue and rule-set management, user/role administration, audit access | Global |
| `district_officer` | District-level planning and compliance work | District (covers its blocks and panchayats) |
| `block_officer` | Block-level planning and compliance work | Block |
| `panchayat_officer` | Panchayat-level project preparation and compliance work | Panchayat |
| `auditor` | Read-only inspection of projects, assessments, reports, and audit events | Granted scope; may be global |

A user may hold more than one role. The effective permission is the union of
granted capabilities, but scope never widens beyond the most specific valid
grant for a given resource. Role grants are audited.

## 3. Capability matrix

`Y` = allowed within scope; `—` = denied; `own` = only records the caller
created or is assigned; `read` = read-only.

| Capability | admin | district_officer | block_officer | panchayat_officer | auditor |
|---|---|---|---|---|---|
| Sign in / view own profile | Y | Y | Y | Y | Y |
| View officer dashboard | Y | Y | Y | Y | read |
| Create project | Y | Y | Y | Y | — |
| View projects | Y (all) | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| Edit project | Y | Y (scope, editable state) | Y (scope, editable state) | Y (scope, editable state) | — |
| Archive project | Y | Y (scope, permitted state) | Y (scope, permitted state) | Y (scope, permitted state) | — |
| Upload/replace project documents | Y | Y (scope) | Y (scope) | Y (scope) | — |
| Review extracted facts | Y | Y (scope) | Y (scope) | Y (scope) | — |
| Run planning | Y | Y (scope) | Y (scope) | Y (scope) | — |
| View planning runs and recommendations | Y (all) | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| Compare schemes | Y | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| Run convergence assessment | Y | Y (scope) | Y (scope) | Y (scope) | — |
| Generate/edit draft roadmap | Y | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| Run compliance assessment | Y | Y (scope) | Y (scope) | Y (scope) | — |
| View check results and missing items | Y (all) | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| Record officer review | Y | Y (own, scope) | Y (own, scope) | Y (own, scope) | — |
| Generate report | Y | Y (scope, own) | Y (scope, own) | Y (scope, own) | — |
| View/export report | Y | Y (scope) | Y (scope) | Y (scope) | read (scope) |
| View verified scheme catalogue | Y | Y | Y | Y | Y |
| Create/edit draft catalogue and guideline data | Y | — | — | — | — |
| Verify catalogue/rule set | Y, with author ≠ reviewer | — | — | — | — |
| Manage users, roles, scopes | Y | — | — | — | — |
| View audit events | Y | — | — | — | Y |
| View review queue | Y | Y (scope, read) | Y (scope, read) | Y (scope, read) | Y (read) |

### 3.1 Capabilities that are not role grants

These are enforced by the system, not by a user's role:

- **Rule outcomes** (`check_results.status`) are written only by the
  deterministic evaluator identity, never by an officer or an LLM.
- **Issued reports** are immutable; no role may edit their snapshot.
- **Audit events** are append-only; no role may update or delete them.
- **Extraction metadata** (confidence, extraction model, page reference) is
  writable only by the extraction pipeline; officers may only review the fact
  status and note.
- **Catalogue verification** requires four eyes: the verifier must not be the
  author of the rule or rule set.

## 4. Geographic scope

Scope is stored in `user_roles` using exactly one of `district_id`, `block_id`,
or `panchayat_id`, matching `scope_type` (`global`, `district`, `block`,
`panchayat`). A check constraint prevents mixed scope columns.

| Scope | Can see | Can write |
|---|---|---|
| `global` | All rows permitted by role | All rows permitted by role |
| `district` | Projects and related records in that district, including its blocks and panchayats | Within that district |
| `block` | Projects in that block and its panchayats | Within that block |
| `panchayat` | Projects in that panchayat | Within that panchayat |

A project's location is relational (`project_locations` referencing
`districts`/`blocks`/`panchayats`), not free text. The database helper
`app.scope_covers(...)` is the single source of truth for scope comparison.

## 5. Role lifecycle

1. **Request** — a department head requests access for an officer, naming the
   role and geographic scope.
2. **Approval** — an administrator creates or activates the Supabase identity
   mapping and inserts the `users`, `officer_profiles`, and `user_roles` rows.
3. **Notification** — the officer is informed of their role and scope.
4. **Review** — role grants are reviewed at least annually (operational policy,
   not automated).
5. **Revocation** — an administrator revokes `user_roles` or sets
   `users.is_active = false`. Historical records remain attributable.
6. **Audit** — every create/update/revoke writes an `audit_events` row with the
   actor, target, before/after values, and request ID.

Deleting a Supabase identity must not delete the `public.users` row; it is
deactivated so historical assessments and audit trails survive.

## 6. Separation of duties

| Activity | Author | Reviewer | Enforced by |
|---|---|---|---|
| Scheme/guideline metadata | Admin | Different admin/verifier | Four-eyes check on verification |
| Rule set | Rule author | Different verifier | `author_id != reviewer_id` and `verification_status` transition |
| Compliance run | Officer | Officer or auditor may review; no status mutation | Evaluator-only write policy; officer review is separate |
| Report issue | Officer | Immutable after issue | Trigger + no update policy for issued rows |

An officer may disagree with a result and record a review note. That note is
evidence for a human authority; it does not rewrite `check_results`.

## 7. Authorization failure behaviour

| Situation | API response | UI behaviour |
|---|---|---|
| No token / invalid token | `401` | Redirect to sign-in |
| Valid token, inactive user | `401` | Access disabled message |
| Authenticated but not permitted | `403` | Permission-denied state, no data shown |
| Resource outside scope | `404` where disclosure would leak existence; `403` otherwise | Generic not-found/permission message |
| Database policy denies despite service allow | `403` + server error log | Permission-denied; this is treated as a bug |

The backend is authoritative. Hiding a button in the UI is cosmetic and is never
counted as an authorization control.

## 8. Service identities (not human roles)

| Identity | Used by | Constraints |
|---|---|---|
| `sw_migration` | Migration runner | DDL only; never used by the API |
| `sw_app` | FastAPI runtime | Enforces RLS; no `BYPASSRLS`; member login role only |
| `sw_service` | Ingestion/indexing/evaluator jobs | Scoped; no cross-user reads without an explicit job contract |

`SUPABASE_SERVICE_ROLE_KEY` is restricted to migrations and explicitly labelled
ingestion jobs. It must never appear in a request path or a frontend bundle.

## 9. Open role decision

The current schema has no dedicated `scheme_verifier` role. Until the project
owner approves one:

- verification is performed by `admin`, subject to author ≠ reviewer;
- any proposal to add a role requires a migration, RLS policy update, and the
  full authorization test matrix;
- no code may simulate a verifier role by trusting a client claim.
