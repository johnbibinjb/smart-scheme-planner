# Row Level Security Design and Test Plan

Status: Proposed · Phase: 1 · Depends on: [ADR-0001](../architecture/adr/0001-auth-and-rls.md)

## 1. Position

RLS is **defence in depth, not the primary control**. The service layer
authorizes every request explicitly and returns 403 before SQL runs. RLS exists
so that a mistake in one repository method cannot become a cross-district data
leak.

Two consequences that must be stated plainly:

- A connection that can bypass RLS (Supabase `service_role`, Postgres
  superuser, `BYPASSRLS` attribute) is **never** the runtime connection.
- RLS with `ENABLE` but no `FORCE` is bypassed by the table owner. 48 of the 50
  application tables therefore use `ALTER TABLE ... FORCE ROW LEVEL SECURITY`,
  and tests run as a **non-owner login role** (`sw_test_app`, a member of
  `sw_app`, no `BYPASSRLS`).

**Documented exception — `roles` and `user_roles` are `ENABLE` but not
`FORCE`.** The `SECURITY DEFINER` helpers (`app.has_role`,
`app.scope_covers`) must read role membership while evaluating every other
policy. With `FORCE` set, those reads would re-enter the policy on `user_roles`
and recurse. Since requests never execute as the table owner, RLS still applies
to every real request; the exception only exempts the definer functions. A test
asserts the exception list is exactly these two tables, so it cannot quietly
grow.

## 2. Roles

| Role | Used by | RLS | Notes |
|---|---|---|---|
| `sw_migration` | migrations only | owner | DDL; never used by the app |
| `sw_app` | FastAPI runtime | **enforced** | `NOLOGIN` group role, granted to the app login |
| `sw_service` | ingestion/indexing jobs | enforced | Still scoped; no legitimate use for cross-user reads |

The application login role is a `LOGIN` role that is a member of `sw_app`, and
has no `BYPASSRLS` attribute.

## 3. Identity propagation

Axios bearer JWT → FastAPI dependency verifies signature, `exp`, `iss`, `aud` →
loads the user's roles and scopes → each request's DB session executes, inside a
transaction:

```sql
-- implemented in backend/app/database/engine.py::apply_request_identity
select set_config('app.user_id',        '<uuid>', true);
select set_config('app.env',            'production', true);
select set_config('app.write_context',  'request', true);
```

`set_config(..., true)` is `SET LOCAL` semantics — transaction-scoped, safe with
PgBouncer transaction pooling, and it accepts **bound parameters**. (Plain
`SET LOCAL app.user_id = $1` is a syntax error in PostgreSQL; string
concatenation into `SET` is forbidden here.) A session that forgot to set
`app.user_id` must read **zero rows**, never all rows — every policy predicate
returns false when the setting is absent. Verified by
`test_03_rls.py::test_t5_no_identity_reads_nothing`.

### Session variables

| Variable | Values | Enforced effect |
|---|---|---|
| `app.user_id` | uuid | Who the request is. Absent ⇒ no rows anywhere. |
| `app.env` | `development` \| `test` \| `production` | Synthetic catalogue rows (`is_synthetic = true`) are visible only in development/test. Defaults to `production` when unset. |
| `app.write_context` | `request` \| `evaluator` | `check_results`, `assessment_runs`, `planning_runs`, `recommendations` writes require `evaluator`. No officer-facing route can set it. |
| `app.role_codes` | comma-separated | Diagnostic only. **Authorization always reads `user_roles`**, never this string. |

`app.write_context` is the database-level reason an LLM cannot move a
`check_results.status`: the INSERT policy requires that variable, and the value
is set only inside the deterministic evaluator's transaction.

Helper functions (schema `app`, `STABLE`):

- `app.current_user_id() → uuid` — reads `app.user_id`; falls back to
  `auth.uid()` via dynamic SQL when Supabase provides it, so one policy dialect
  serves both the SQLAlchemy path and direct PostgREST access (ADR-0001).
- `app.has_role(text) → boolean` — `SECURITY DEFINER`, reads `user_roles`.
- `app.scope_covers(district_id, block_id, panchayat_id) → boolean` —
  `SECURITY DEFINER`; true if the caller holds `global` scope, or a matching
  `district`/`block`/`panchayat` scope.
- `app.env()`, `app.write_context()` — read the variables above with fail-closed
  defaults.

## 4. Policy matrix

`Y` = allowed, `–` = denied by policy (no row visible / no row writable),
`own` = only rows created by the caller, `scope` = only rows whose
`district_id`/`block_id`/`panchayat_id` the caller's `user_roles` covers.

| Table | admin | district_officer | block_officer | panchayat_officer | auditor |
|---|---|---|---|---|---|
| `departments`, `districts`, `blocks`, `panchayats` | RW | R | R | R | R |
| `users` | RW | R (self) | R (self) | R (self) | R (all)¹ |
| `user_roles` | RW | R (self) | R (self) | R (self) | R (self) |
| `roles` | RW | R | R | R | R |
| `schemes`, `scheme_versions` (verified only) | R | R | R | R | R |
| `schemes`, `scheme_versions` (draft/pending) | RW | – | – | – | – |
| `eligibility_criteria`, `permitted_activities`, `restrictions`, `funding_conditions`, `required_documents`, `scheme_timeline_stages`, `convergence_rules`, `scheme_authorities` | RW | R (verified parent) | R (verified parent) | R (verified parent) | R (verified parent) |
| `source_records`, `guideline_documents`, `guideline_clauses`, `document_chunks` | RW | R (verified) | R (verified) | R (verified) | R (verified) |
| `rule_sets`, `rules` (verified) | R | R | R | R | R |
| `rule_sets`, `rules` (draft/pending) | RW | – | – | – | – |
| `projects` | RW (all) | Y scope + insert | Y scope + insert | Y scope + insert | R scope |
| `project_*` satellite tables | RW (all) | Y scope | Y scope | Y scope | R scope |
| `project_documents`, `document_pages`, `extracted_facts` | RW (all) | Y scope | Y scope | Y scope | R scope |
| `processing_jobs` | RW (all) | Y scope + own insert | Y scope + own insert | Y scope + own insert | R scope |
| `planning_runs`, `recommendations`, `recommendation_citations` | R all | R scope | R scope | R scope | R scope |
| `comparisons`, `comparison_items` | R all | Y scope | Y scope | Y scope | R scope |
| `convergence_assessments`, `roadmaps`, `roadmap_stages` | R all | Y scope | Y scope | Y scope | R scope |
| `assessment_runs`, `check_results`, `assessment_missing_items` | R all | R scope | R scope | R scope | R scope |
| `officer_reviews` | R all | Y scope + own insert | Y scope + own insert | Y scope + own insert | R scope |
| `reports` | R all | Y scope + own insert | Y scope + own insert | Y scope + own insert | R scope |
| `audit_events` | R | – | – | – | R (append-only for all) |

Write rules that are **not** role-based and must still be enforced:

- ¹ `users` visibility was widened in migration `0009`: auditors may read all
  user rows so project and assessment responses can show the officer who
  created or reviewed a record. Auditors gain no write policy.
- `processing_jobs`: a job must be anchored to a project, project document or
  guideline document. Visibility follows the anchor through the nested RLS
  read; insertion additionally requires `requested_by = app.current_user_id()`.
  A job may not float free of the records it is allowed to touch.

- `audit_events`: no `UPDATE`/`DELETE` policy for any role → append-only.
- `reports`: `UPDATE` allowed only while `status='draft'`, and never on
  `content_snapshot` once `issued` (trigger, not policy).
- `check_results`: no `INSERT`/`UPDATE` policy for any officer role. Rows are
  written by the backend's evaluator identity (`sw_service` + service-layer
  ownership check). This makes "the officer's LLM cannot move a status" a
  database-level fact as well as a code-level one.
- `extracted_facts`: an officer may update only `status`, `reviewed_by`,
  `reviewed_at`, `reviewer_note` (column-level grants), never `confidence` or
  `extraction_model`.

## 5. Test plan (Phase 1 acceptance evidence)

Run against a real PostgreSQL instance with fixtures, not mocks. **At minimum
two non-admin roles, as AGENTS.md requires.**

| # | Test | Expected |
|---|---|---|
| T1 | `district_officer` for Kanniyakumari selects `projects` | sees only their district's rows |
| T2 | `block_officer` scoped to Tirunelveli selects `projects` (both fixtures are in Kanniyakumari) | sees only their own block's project, no Kanniyakumari rows |
| T3 | `panchayat_officer` inserts a project in a panchayat outside their scope | rejected (policy `WITH CHECK` fails) |
| T4 | Any role selects `audit_events` then attempts `UPDATE`/`DELETE` | select per matrix; update/delete fail |
| T5 | Session with no `app.user_id` set (forgotten propagation) | 0 rows from every scoped table |
| T6 | Officer attempts to `INSERT` a `check_results` row directly | permission denied |
| T7 | `auditor` attempts any `INSERT`/`UPDATE` on `projects` | denied |
| T8 | Non-admin attempts to insert a `rule_sets` row | denied |
| T9 | Non-admin queries an unverified `scheme_versions` row | 0 rows |
| `T10` | Any role attempts `SET ROLE` to a role it is not a member of; runtime role inspected for `rolbypassrls`/`rolsuper` | `SET ROLE` denied; both flags false |
| T11 | `sw_app` queries a table with RLS forced but no policy | 0 rows |
| T12 | Officer deletes a `project_documents` row for a project under review, then for a draft project | first deletes 0 rows; second deletes 1 |

Each of T1–T12 is a separate pytest case in `backend/tests/test_03_rls.py`
(`test_t1_…` through `test_t12_…`), plus one case proving an officer cannot
record a review under another user's identity. A missing policy is a failing
test, not an observation.

## 6. RLS and the service layer — who wins

If the service layer allows an action and RLS denies it, the request fails with
403 and the mismatch is a **bug to fix in the service layer's understanding of
scope**. RLS is never relaxed to make a feature work; if a legitimate feature
needs a wider read, the policy is changed deliberately and a test is added.

## 7. Known limitation

Column-level security is used only on `extracted_facts` and `reports`. Extending
it further multiplies maintenance cost without matching a real threat in this
system. This is a documented limit, not an oversight.
