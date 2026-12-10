# SchemeWise AI — Documentation

Project: **KKH-26 — Government Schemes Planning & Decision Support System**
Department: District Rural Development Agency (DRDA), Kanniyakumari
Track: Software & AI

This folder holds the design record. Any implementation that disagrees with
these documents is a defect in one of them, and the disagreement must be
resolved explicitly rather than silently.

## Index

| Document | What it decides |
|---|---|
| [`architecture/system-architecture.md`](architecture/system-architecture.md) | Layer boundaries, request flows for Workflow A and B, trust boundaries, AI safety controls |
| [`architecture/adr/0001-auth-and-rls.md`](architecture/adr/0001-auth-and-rls.md) | Supabase Auth as identity provider, role loading per request, RLS identity propagation — **status: Accepted** |
| [`architecture/adr/0002-vector-store-persistence.md`](architecture/adr/0002-vector-store-persistence.md) | Canonical chunk storage vs vector storage, deployment persistence — **status: Proposed** |
| [`database/er-model.md`](database/er-model.md) | Entity-relationship model and the traceability invariants the schema must hold |
| [`database/schema.md`](database/schema.md) | Table-by-table design: keys, constraints, indexes, enum domains |
| [`database/rls.md`](database/rls.md) | Row Level Security policy matrix and the tests that must prove it |
| [`business-rules/rule-model.md`](business-rules/rule-model.md) | Rule schema, constrained expression language, evaluator contract, `PASS`/`FAIL`/`PENDING` semantics, convergence policy |
| [`business-rules/data-authority-policy.md`](business-rules/data-authority-policy.md) | How unverified scheme data is admitted, labelled, quarantined and promoted |
| [`deployment/local-development.md`](deployment/local-development.md) | Setup, migration/seed/healthcheck commands, test suite, environment gaps |

## Phase status

| Phase | State | Gate met? |
|---|---|---|
| 1 — Database & project foundation | **Executable work complete**: 7 reversible migrations, seeds, RLS policies, healthcheck, 40 passing database tests | **Yes** (see caveats below) |
| 2 — Backend & API foundation | Not started | No |
| 3 — Frontend application | Not started | No |
| 4 — AI engines | Not started | No |

### Phase 1 evidence

| Deliverable (AGENTS.md §5) | Where | Verified by |
|---|---|---|
| ER diagram | `docs/database/er-model.md` | Review |
| Schema documentation | `docs/database/schema.md` | Review |
| Migrations (ordered, reversible) | `backend/migrations/0001–0007` | `test_01_migrations.py` incl. full down/up cycle |
| Seed scripts | `backend/migrations/seeds/0001_development_seed.sql` | Applied to `schemewise_dev` |
| RLS policies | `backend/migrations/0007_rls.up.sql` | `test_03_rls.py`, T1–T12 plus an officer-review identity case, run as a non-superuser role |
| Database connection test | `backend/app/database/healthcheck.py` | Run against local PostgreSQL 16.2 |
| Database tests | `backend/tests/` | `pytest`: **40 passed** |

Phase 1 gate: migrations apply cleanly from an empty cluster; constraints and
triggers reject the records the policy forbids; access policies are tested with
two different officer scopes plus admin and auditor; no secret values exist in
any tracked file (`.env` is gitignored, `.env.example` holds placeholders only).

Caveats that are not gate failures:
- Verified against **local PostgreSQL 16.2**, not against a Supabase project.
  Nothing in the schema requires Supabase, but the production connection has not
  been exercised.
- The repository is **not yet under version control**. Run `git init` before
  Phase 2 so the first commit establishes the baseline.
- No real scheme or guideline data exists yet; that is the data-authority
  policy working as intended, not missing work.

## Open decisions blocking Phase 1 completion

1. **ADR-0002** — vector store persistence on Render (Proposed).
2. **Data authority policy** — written, but unenforceable until the DRDA-side
   verification owner and the reference copies of each guideline are named.

Resolved: **ADR-0001** — Supabase Auth is the identity provider; the database
stores no credential material; roles are loaded per request from `user_roles`.

## Environment variables introduced by ADR-0001

Names only, no values. Real values live in the hosting environment, never in the
repository.

```
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_JWKS_URL=            # https://<project>.supabase.co/auth/v1/.well-known/jwks.json
SUPABASE_SERVICE_ROLE_KEY=    # server-side only; never in VITE_* variables
```

## Conventions used in these documents

- `PENDING` means *insufficient evidence*, never a soft pass.
- `verification_status` values: `draft`, `pending_verification`, `verified`,
  `superseded`, `rejected`.
- A "rule" is always deterministic and versioned; an LLM never produces a
  rule result.
- Anything the system cannot attribute to a clause, page and document version
  is not a finding and must not be displayed as one.
