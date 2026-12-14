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
| [`requirements/functional-requirements.md`](requirements/functional-requirements.md) | Numbered functional baseline, priorities, phases, acceptance evidence, explicit non-requirements |
| [`requirements/non-functional-requirements.md`](requirements/non-functional-requirements.md) | Security, privacy, reliability, performance, accessibility, explainability, audit targets |
| [`requirements/user-roles.md`](requirements/user-roles.md) | Role capabilities, geographic scope, separation of duties, service identities |
| [`requirements/user-workflows.md`](requirements/user-workflows.md) | Workflows A/B/C/D, failure paths, status semantics, human decision boundary |
| [`architecture/system-architecture.md`](architecture/system-architecture.md) | Layer boundaries, request flows for Workflow A and B, trust boundaries, AI safety controls |
| [`architecture/component-architecture.md`](architecture/component-architecture.md) | Component responsibilities, dependency rules, planned API surface, test seams |
| [`architecture/engine-architecture.md`](architecture/engine-architecture.md) | Engine A/B internals, contracts, deterministic/AI boundary, failure semantics |
| [`architecture/phase-4-ai-engines.md`](architecture/phase-4-ai-engines.md) | Phase 4 implementation record, API surface, configuration, verified tests and live-provider gaps |
| [`architecture/phase-5-integration-hardening.md`](architecture/phase-5-integration-hardening.md) | Phase 5 contract audit, fixed defects, security/performance review, residual risks |
| [`architecture/data-flow.md`](architecture/data-flow.md) | Context/level-1 data flow, stores, trust boundaries, report reproduction chain |
| [`architecture/technology-stack.md`](architecture/technology-stack.md) | Versions, rationale, deployment topology, environment variables, deferred integrations |
| [`architecture/adr/0001-auth-and-rls.md`](architecture/adr/0001-auth-and-rls.md) | Supabase Auth as identity provider, role loading per request, RLS identity propagation — **status: Accepted** |
| [`architecture/adr/0002-vector-store-persistence.md`](architecture/adr/0002-vector-store-persistence.md) | Canonical chunk storage vs vector storage, deployment persistence — **status: Proposed** |
| [`database/er-model.md`](database/er-model.md) | Entity-relationship model and the traceability invariants the schema must hold |
| [`database/schema.md`](database/schema.md) | Table-by-table design: keys, constraints, indexes, enum domains |
| [`database/rls.md`](database/rls.md) | Row Level Security policy matrix and the tests that must prove it |
| [`business-rules/rule-model.md`](business-rules/rule-model.md) | Rule schema, constrained expression language, evaluator contract, `PASS`/`FAIL`/`PENDING` semantics, convergence policy |
| [`business-rules/data-authority-policy.md`](business-rules/data-authority-policy.md) | How unverified scheme data is admitted, labelled, quarantined and promoted |
| [`deployment/local-development.md`](deployment/local-development.md) | Setup, migration/seed/healthcheck commands, test suite, environment gaps |
| [`installation.md`](installation.md) | Prerequisites, first-time backend/frontend setup, environment variable groups |
| [`api/api-reference.md`](api/api-reference.md) | Authentication, capabilities, error envelope, endpoint groups, pagination and timeouts |
| [`testing/testing-guide.md`](testing/testing-guide.md) | Exact commands, observed counts, coverage map, security checks and untested gaps |
| [`troubleshooting.md`](troubleshooting.md) | Startup, database, auth, upload, RAG, OCR, Gemini, frontend and deployment failures |
| [`demo/demo-guide.md`](demo/demo-guide.md) | Pre-demo checklist, Workflow A/B script, fallback scenarios and judge FAQ |
| [`deployment/production-deployment.md`](deployment/production-deployment.md) | Vercel/Render/Supabase topology, AI/Chroma disk, Tesseract options, smoke tests, blockers |

## Phase status

| Phase | State | Gate met? |
|---|---|---|
| 1 — Database & project foundation | **Executable work complete**: 7 reversible migrations, seeds, RLS policies, healthcheck, 40 passing database tests | **Yes** (see caveats below) |
| Foundation addendum — requirements, architecture, app shells | **Complete**: requirements baseline, four architecture records, React/Vitest shell, FastAPI health endpoint, documentation | **Yes** for the foundation scope |
| 2 — Backend & API foundation | **Executable work complete**: migrations `0008`–`0009`, ORM/repositories, Supabase Auth + RBAC, project/catalogue/document APIs, rule evaluator, 154 backend tests | Implementation verified; owner sign-off pending |
| 3 — Frontend application | **Executable work complete**: authenticated officer workflows, scoped projects, documents, catalogue/comparison, stored compliance results, 14 Vitest tests at Phase 3 close | Implementation verified; owner sign-off pending |
| 4 — AI engines | **Executable work complete against synthetic fixtures**: RAG, planning, convergence/roadmap, deterministic compliance, document extraction/fact review, Gemini explanation adapter, reports and frontend wiring; 175 backend tests, 143 AI tests (1 skipped), 22 frontend tests after Phase 5 | Local implementation verified; live provider/OCR/vector-store and official-corpus verification pending |
| 5 — Integration, hardening and handover | **Executable work complete**: API/UI contract audit, full Workflow A/B API E2E, extended client timeouts, production URL build guard, API security headers, upload threadpool offload, stale-citation guard, Render AI/disk configuration, deployment/testing/troubleshooting/demo documentation | Local verification passed; cloud deployment and live providers remain unverified |

### Phase 1 evidence

| Deliverable (AGENTS.md §5) | Where | Verified by |
|---|---|---|
| ER diagram | `docs/database/er-model.md` | Review |
| Schema documentation | `docs/database/schema.md` | Review |
| Migrations (ordered, reversible) | `backend/migrations/0001–0007` | `test_01_migrations.py` incl. full down/up cycle |
| Seed scripts | `backend/migrations/seeds/0001_development_seed.sql` | Applied to `schemewise_dev` |
| RLS policies | `backend/migrations/0007_rls.up.sql` | `test_03_rls.py`, T1–T12 plus an officer-review identity case, run as a non-superuser role |
| Database connection test | `backend/app/database/healthcheck.py` | Run against local PostgreSQL 16.2 |
| Database tests | `backend/tests/` | `pytest`: **40 database tests passed**; full backend suite **154 passed** including Phase 2 API/auth/storage and Phase 3 dependency tests |

Phase 1 gate: migrations apply cleanly from an empty cluster; constraints and
triggers reject the records the policy forbids; access policies are tested with
two different officer scopes plus admin and auditor; no secret values exist in
any tracked file (`.env` is gitignored, `.env.example` holds placeholders only).

### Foundation addendum evidence (2026-12-11)

| Deliverable | Where | State |
|---|---|---|
| Functional requirements | `docs/requirements/functional-requirements.md` | Documented |
| Non-functional requirements | `docs/requirements/non-functional-requirements.md` | Documented |
| Roles and workflows | `docs/requirements/user-roles.md`, `user-workflows.md` | Documented |
| Component/engine/data-flow/technology records | `docs/architecture/` | Documented |
| React + TypeScript shell | `frontend/` | Runnable; 3 Vitest tests pass |
| FastAPI shell + health endpoint | `backend/app/main.py`, `backend/main.py` | Runnable; 8 API tests pass |
| Frontend and backend env examples | `frontend/.env.example`, `backend/.env.example` | Present with placeholders |
| No secrets committed | repository scan | Confirmed: no `.env` files or credential values tracked; examples contain placeholders only |

Caveats that are not gate failures:
- Verified against **local PostgreSQL 16.2**, not against a Supabase project.
  Nothing in the schema requires Supabase, but the production connection has not
  been exercised.
- The repository is under git; commit `0cad8cc` establishes the database
  foundation. The addendum and the Phase 2 work are uncommitted and awaiting
  review.
- No real scheme or guideline data exists yet; that is the data-authority
  policy working as intended, not missing work.
- The frontend shell described here was superseded by the Phase 3 officer
  application; see the Phase 3 evidence below.

### Phase 2 evidence

| Deliverable (AGENTS.md §5) | Where | Verified by |
|---|---|---|
| Durable processing-job state | `backend/migrations/0008_processing_jobs.up.sql` | `test_01_migrations.py`, `test_02_constraints.py` |
| Auditor display-identity read policy | `backend/migrations/0009_auditor_user_visibility.up.sql` | Project API tests as auditor |
| ORM models and relationships | `backend/app/models/` (51 mapped tables) | `test_10_models_and_rules.py` |
| Auth, token verification, RBAC | `backend/app/security/`, `app/services/auth.py`, `app/api/v1/routes/auth.py` | `test_11_api_auth.py`: signature, issuer, audience, expiry, role and revocation cases |
| Project CRUD, scope, status transitions, audit | `backend/app/services/projects.py`, `app/repositories/projects.py` | `test_12_api_projects.py` |
| Verified/effective scheme catalogue | `backend/app/services/schemes.py`, `app/repositories/schemes.py` | `test_13_api_schemes.py` |
| Private document upload and access | `backend/app/services/documents.py`, `app/storage/` | `test_14_api_documents.py` |
| Honest engine placeholders (Phase 2 state) | `backend/app/api/v1/routes/planning.py`, `compliance.py` | Superseded in Phase 4; Phase 2 tests asserted typed `501` and no fabricated results |
| Deterministic rule evaluator | `backend/app/rules/evaluator.py` | `test_10_models_and_rules.py`: PASS/FAIL/PENDING, missing evidence, malformed expressions |
| Full backend suite | `backend/tests/` | `pytest -q`: **154 passed** (147 at Phase 2 close, plus Phase 3 reference/assessment-list coverage) |

Caveats that are not gate failures:
- No Supabase project is provisioned. Auth and Storage network calls are
  verified through injected fakes and `LocalStorage`; live login and bucket
  behaviour still need a smoke test.
- At Phase 2 close the engines were not implemented: planning/compliance
  endpoints returned `501 not_implemented` and only stored assessment runs could
  be read. This was superseded by the Phase 4 implementation; see the Phase 4
  evidence below.
- The React shell has been superseded by the Phase 3 officer application; see
  the Phase 3 evidence below.

### Phase 3 evidence (2026-12-12)

| Deliverable (AGENTS.md §5) | Where | Verified by |
|---|---|---|
| Central API/session layer, typed contracts | `frontend/src/services/`, `frontend/src/types/` | TypeScript check; mocked API tests |
| Auth context, protected routes, capabilities | `frontend/src/contexts/AuthContext.tsx`, `components/auth/`, `lib/capabilities.ts` | `App.test.tsx`: unauthenticated redirect, login, role denial |
| Responsive authenticated shell | `frontend/src/layouts/AppShell.tsx` | `App.test.tsx`: desktop/mobile navigation |
| Project list, create/edit/detail, status and scope | `frontend/src/pages/ProjectsPage.tsx`, `ProjectFormPage.tsx`, `ProjectDetailPage.tsx` | `ProjectFormPage.test.tsx`; backend project tests |
| Private document workspace | `frontend/src/features/documents/DocumentsPanel.tsx` | `DocumentsPanel.test.tsx`: DPR type rejection, upload |
| Scheme discovery, detail, comparison | `frontend/src/pages/SchemeDiscoveryPage.tsx`, `SchemeDetailPage.tsx`, `ComparisonPage.tsx` | `SchemeDiscoveryPage.test.tsx`: catalogue, filter, comparison |
| Planning/convergence honesty (Phase 3 state) | `PlanningRequirementsPage.tsx`, `RecommendationsPage.tsx`, `ConvergencePage.tsx` | Phase 3 rendered typed Phase 4 unavailable states with no invented results; the placeholder component was removed and the pages were superseded by the Phase 4 wiring below |
| Stored compliance results (Phase 3 state) | `CompliancePage.tsx`, `AssessmentDetailPage.tsx` | `AssessmentDetailPage.test.tsx`: PASS/FAIL/PENDING, citations, missing items |
| Reports, settings, error states (Phase 3 state) | `ReportsPage.tsx`, `SettingsPage.tsx`, `NotFoundPage.tsx`, `RouteErrorPage.tsx` | Report generation was unavailable; profile read-only; 404 test |
| Backend read-only dependencies | `GET /reference`, project document list, assessment history/labels | `test_16_api_reference_lists.py`; 154 backend tests |
| Deployment preparation | `frontend/vercel.json`, `render.yaml`, `docs/deployment/production-deployment.md` | Configuration reviewed; **not executed** |

Validation actually run in `frontend/`: `npm run test:run` — **14 passed**;
`npm run typecheck` — passed; `npm run lint` — exits 0 with warnings;
`npm run build` — passed. Backend: `pytest -q` — **154 passed**;
`ruff check .` — passed.

Caveats that are not gate failures:
- No Supabase, Vercel or Render project is provisioned. Live login, uploads,
  CORS and deployed routing are unverified; production is not released.
- At Phase 3 close, planning, new assessment execution, extraction/fact review
  and report generation remained Phase 4 work and the UI showed them as
  unavailable. The Phase 4 section below records their implementation.
- Project category, beneficiary counts and outcome metrics are not in the Phase 2
  schema and are deliberately not collected.
- Frontend tests mock the API boundary; there is no browser E2E suite against a
  running backend.
- The main built JavaScript chunk is about 648 kB (185 kB gzip).

### Phase 4 evidence (2026-12-14)

| Deliverable (AGENTS.md §5) | Where | Verified by |
|---|---|---|
| AI package and deterministic/AI boundary | `ai/`, `backend/app/services/ai_runtime.py` | AI unit suite: 142 passed, 1 skipped |
| Document extraction and OCR fallback | `ai/ingestion/`, `backend/app/services/document_intelligence.py` | PDF/text-layer and stubbed OCR tests; live Tesseract not installed |
| Chunking, embeddings and retrieval | `ai/ingestion/chunking.py`, `ai/embeddings/`, `ai/retrieval/` | Chunk metadata, hash embedder, Chroma/in-memory adapters, min-score filtering tests |
| Engine A planning, comparison, convergence, roadmap | `ai/scheme_planning/`, `backend/app/services/planning.py` | Synthetic API tests `test_15_api_engines.py` (21) and UI tests |
| Engine B deterministic compliance, reviews, reports | `ai/compliance/`, `backend/app/services/assessment_engine.py` | `test_15_api_engines.py`, existing rule evaluator tests; rule outcomes never set by LLM |
| Gemini extraction/explanation adapter | `ai/llm/gemini.py`, `ai/prompts/` | Fake-transport tests for validation, timeout, retry, injection and fallback; **no live call** |
| Officer fact review/correction and guideline indexing | `backend/app/services/document_intelligence.py`, `test_16_api_intelligence.py` | 10 API intelligence tests; correction stored as new fact with original rejected |
| Frontend Phase 4 workflows | `frontend/src/pages/RecommendationsPage.tsx`, `ConvergencePage.tsx`, `CompliancePage.tsx`, `AssessmentDetailPage.tsx`, `ComparisonPage.tsx`, `features/documents/` | 22 Vitest tests across 9 files |
| Phase 4 implementation record | `docs/architecture/phase-4-ai-engines.md` | Review |

Validation actually run: backend `pytest -q` — **171 passed**; `ruff check app
tests` — passed; root AI `pytest -q ai/tests` — **142 passed, 1 skipped**;
`ruff check ai` — passed; frontend `npm run test:run` — **22 passed**,
`npm run typecheck` — passed, `npm run lint` — exits 0 with warnings,
`npm run build` — passed. OpenAPI: 29 paths / 34 operations.

Caveats that are not gate failures:
- No Gemini key, Sentence Transformers model or Tesseract binary is provisioned;
  live provider/OCR/embedding verification was not performed.
- No persistent ChromaDB production volume was provisioned or restart-tested.
- No official scheme/guideline corpus or verified rule sets are loaded; all
  evidence uses clearly labelled synthetic fixtures.
- No browser E2E suite runs against a live backend; frontend tests mock the API.
- Report export is a JSON snapshot; PDF/DOCX export and a background worker are
  not implemented.
- Phase 4 acceptance is therefore **implementation verified locally; not yet
  production-ready**. Phase 5 integration and hardening are recorded below.

### Phase 5 evidence (2026-12-14)

| Deliverable | Where | Verified by |
|---|---|---|
| Contract audit | Frontend service modules vs generated OpenAPI | All 29 backend paths have matching client calls; no duplicate route modules found |
| Workflow A E2E | `backend/tests/test_17_phase5_e2e.py` | Login → project → guideline index → analyze/recommend (citations) → compare → convergence → roadmap |
| Workflow B E2E | `backend/tests/test_17_phase5_e2e.py` | Upload → extract → confirm fact → assess → correct data → rerun PASS → review → report checksum → auditor denial |
| Planning citation integrity | `backend/app/services/planning.py` | Stale vector citations are resolved against `guideline_clauses`, excluded with a warning, and flushed inside the evaluator context; full-suite regression covered |
| Frontend timeouts | `frontend/src/services/api/client.ts` and feature modules | 90 s planning/assessment/report, 120 s upload/download, 180 s extraction |
| Production URL guard | `frontend/src/services/api/client.ts`, `frontend/vite.config.ts` | `npm run build` fails without `VITE_API_BASE_URL`; passes when set |
| API security headers | `backend/app/middleware/security_headers.py`, `main.py` | `test_api_health.py`: normal and CORS preflight responses |
| Upload event-loop offload | `backend/app/api/v1/routes/documents.py` | Upload service runs in the threadpool; document API tests pass |
| AI runtime shutdown | `backend/app/services/ai_runtime.py`, `main.py` | Gemini HTTP client closed on app shutdown |
| Chroma persistence contract | `ai/tests/test_store.py` | Adapter reopen returns the stored chunk; hosted disk restart remains a smoke test |
| Render/AI configuration | `render.yaml`, `backend/Dockerfile` | Persistent disk, Chroma/HF paths, Gemini bounds, OCR-disabled native runtime, optional Tesseract image |
| Documentation | `docs/installation.md`, `api/`, `testing/`, `troubleshooting.md`, `demo/`, deployment docs | Review; commands match the executed suite |

Validation actually run: backend `pytest -q` — **175 passed**; `ruff check app
tests` — passed; AI `pytest -q ai/tests` — **143 passed, 1 skipped**;
`ruff check ai` — passed; frontend `npm run test:run` — **22 passed**,
`npm run typecheck` — passed, `npm run lint` — exits 0 with warnings,
`npm run build` — passed with `VITE_API_BASE_URL` set and failed without it
(expected), OpenAPI 29 paths / 34 operations.

Caveats that are not gate failures:
- No Supabase/Render/Vercel project, Gemini key, Tesseract binary, Sentence
  Transformers model or hosted Chroma disk is provisioned; live integration is
  unverified.
- The Dockerfile has not been built locally.
- No browser E2E or load test runs against a deployed environment.
- No official scheme/guideline corpus exists; every engine test uses labelled
  synthetic fixtures.
- Phase 5 acceptance is **local implementation and integration verified; not
  production-ready**.

## Open decisions carried into later phases

1. **ADR-0002** — vector store persistence on Render (Proposed; the code and
   blueprint now use PostgreSQL as canonical plus a 1 GB persistent disk, but no
   hosted disk has been provisioned or restart-tested).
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
JWT_AUDIENCE=authenticated
AUTH_TIMEOUT_SECONDS=10
ALLOW_LOCAL_AUTH=false        # reserved; no local authenticator exists
STORAGE_BACKEND=supabase      # local is development/test only
LOCAL_STORAGE_PATH=./data/documents
SUPABASE_STORAGE_BUCKET=project-documents
SIGNED_URL_TTL_SECONDS=900
```

## Conventions used in these documents

- `PENDING` means *insufficient evidence*, never a soft pass.
- `verification_status` values: `draft`, `pending_verification`, `verified`,
  `superseded`, `rejected`.
- A "rule" is always deterministic and versioned; an LLM never produces a
  rule result.
- Anything the system cannot attribute to a clause, page and document version
  is not a finding and must not be displayed as one.
