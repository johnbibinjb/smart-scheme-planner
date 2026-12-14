# SchemeWise AI

Government scheme planning and project compliance decision support for
authorised officers.

**Hackathon:** Tamil Nadu Skill Hackathon — KKH-26
**Department context:** District Rural Development Agency (DRDA), Kanniyakumari
**Version:** 0.1.0 · Phase 5 integration & handover · 2026-12-14

> SchemeWise AI is decision support, not an approval system. It does not issue,
> sign, or submit administrative, financial, or statutory approvals. Every
> recommendation and compliance finding must remain traceable to an official
> source and a verified rule.

## Current status

| Area | State |
|---|---|
| Requirements baseline | Documented |
| System/component/engine/data-flow architecture | Documented |
| PostgreSQL schema, migrations, seeds, RLS | Implemented and tested against local PostgreSQL 16.2 (migrations `0001`–`0009`) |
| FastAPI API: auth, reference, projects, schemes, documents, planning, compliance, reports | Implemented and tested |
| Supabase Auth login, token verification, roles and capabilities | Implemented and tested with injected auth; live Supabase project not provisioned |
| Phase 3 officer frontend | Implemented and tested |
| Project CRUD, scheme catalogue, private document storage APIs | Implemented and tested |
| Deterministic PASS/FAIL/PENDING rule evaluator | Implemented and unit-tested; invoked by the compliance assessment service |
| Scheme Planning Engine | Implemented with deterministic ranking, exclusions, citations, comparison, convergence and roadmap |
| Compliance Engine | Implemented with deterministic rule outcomes, officer review, missing items and immutable draft reports |
| Document extraction and officer fact review | Implemented; text-layer PDFs tested, scanned-page OCR requires Tesseract |
| Phase 4 frontend workflows | Implemented: recommendations, convergence/roadmap, assessment launcher/review/report, fact review |
| Phase 5 integration and hardening | Implemented and locally verified: Workflow A/B API E2E, extended timeouts, production URL build guard, security headers, upload offload, stale-citation guard |
| Vercel/Render/Supabase deployment | Configuration prepared (including Render disk and AI settings); **not deployed or smoke-tested** |
| Gemini, LangChain, embeddings, ChromaDB, PyMuPDF | Adapters implemented and tested with fakes/synthetic fixtures |
| Tesseract OCR | Adapter implemented; system binary not installed locally; optional Dockerfile added but not built |
| Official scheme/guideline data | None verified or loaded; seeds are synthetic and hidden in production |
| Live AI provider/vector-store verification | Pending credentials and a hosted persistent Chroma volume |
| Production deployment | Not provisioned |

The application does not hide gaps behind placeholder data. Missing evidence,
unavailable AI providers and unindexed guidelines produce explicit warnings or
`PENDING` / `insufficient_evidence` outcomes, never fabricated results.

## The two engines

| Engine | Question | Output |
|---|---|---|
| **A — Scheme Planning** | Which verified schemes can fund this project, in what combination, and through which pathway? | Ranked candidates, exclusions, comparison, convergence assessment, draft roadmap, citations |
| **B — Eligibility & Compliance** | Which guideline conditions does the proposal satisfy, violate, or leave unproven? | `PASS` / `FAIL` / `PENDING` checks, missing documents/approvals, corrective actions, compliance report |

Both engines share the catalogue and evidence layer but keep separate
orchestration and output contracts. Rules decide; AI explains. Missing evidence
produces `PENDING`, never an assumed pass.

## Repository structure

```text
.
├── AGENTS.md                     # Mandatory project instructions
├── README.md
├── docs/
│   ├── requirements/             # Functional, non-functional, roles, workflows
│   ├── architecture/             # System, components, engines, data flow, stack, ADRs
│   ├── database/                 # ER model, schema, RLS
│   ├── business-rules/           # Rule model and data authority policy
│   └── deployment/               # Local development and production deployment
├── frontend/                     # React + TypeScript + Tailwind + shadcn-style
│   └── src/
│       ├── app/                  # Application composition and route tests
│       ├── components/           # UI primitives, guards, shared states
│       ├── contexts/             # Auth, toast and comparison state
│       ├── features/             # Document workspace
│       ├── hooks/                # Async data and debounce hooks
│       ├── layouts/              # Authenticated responsive shell
│       ├── lib/                  # Capabilities, scope, format, validation
│       ├── pages/                # Route pages
│       ├── routes/               # Router and capability-gated routes
│       ├── services/             # Centralized API client and modules
│       ├── test/                 # Setup, fixtures, render helpers
│       └── types/                # API and domain types
├── backend/                      # FastAPI + SQLAlchemy + Pydantic
│   ├── app/
│   │   ├── api/                  # Versioned routers
│   │   ├── core/                 # Configuration, errors, dependencies
│   │   ├── database/             # Engine, identity propagation, healthcheck
│   │   ├── models/               # SQLAlchemy models
│   │   ├── repositories/         # Data access
│   │   ├── schemas/              # Pydantic contracts
│   │   ├── services/             # Business logic
│   │   ├── security/             # Token verification and principals
│   │   ├── rules/                # Deterministic rule evaluator
│   │   ├── storage/              # Local and Supabase document storage
│   │   ├── middleware/           # Request context
│   │   └── utils/
│   ├── migrations/               # Ordered, reversible SQL + seed
│   ├── tests/                    # Database and API tests
│   ├── main.py                   # ASGI entry point
│   └── requirements.txt
├── ai/                           # Phase 4 AI library (ingestion, retrieval,
│   ├── ingestion/  retrieval/  embeddings/   # embeddings, prompts)
│   ├── scheme_planning/  compliance/  prompts/
│   └── tests/
└── scripts/                      # Local development utilities
```

## Quick start

### Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Python | **3.12.x** | Backend, migrations, tests |
| `uv` | current | Python virtual environment |
| Node.js | 20.19+ / 22.12+ (26.x used locally) | Frontend |
| PostgreSQL | 16.x | Database tests and local DB work |
| Tesseract | 5.x | Scanned-page OCR verification; optional for text-layer PDFs |

Do not create the backend virtualenv with Python 3.14: `pgserver`,
`torch`/`sentence-transformers`, and `chromadb` wheel availability is not
guaranteed.

### Backend

```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt

# With backend/.env configured (DATABASE_URL + storage), this is the full API.
# Without DATABASE_URL it starts a liveness-only shell and database routes return 503.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Endpoints:

- `http://localhost:8000/health` — liveness
- `http://localhost:8000/api/v1/health` — versioned liveness
- `http://localhost:8000/docs` — OpenAPI reference (29 paths / 34 operations)
- `http://localhost:8000/redoc` — ReDoc reference
- `/api/v1/auth/login`, `/api/v1/auth/me`, `/api/v1/auth/logout` — Supabase password login and session identity
- `/api/v1/reference` — departments, districts, blocks and panchayats for scoped forms
- `/api/v1/projects` — scoped project CRUD, nested objectives/activities/budgets
- `/api/v1/schemes` — verified, effective catalogue with categories, criteria, funding and restrictions
- `/api/v1/projects/{id}/documents`, `/api/v1/documents/{id}` — validated private uploads, metadata, content, deletion in draft
- `/api/v1/compliance/assessments` — stored assessment history and results
- `/api/v1/planning/*` — analyze, recommend, compare, convergence and roadmap
- `/api/v1/compliance/assess`, `/api/v1/compliance/assessments/{id}/reviews`, `/api/v1/compliance/assessments/{id}/report` — deterministic assessment, officer review and draft report
- `/api/v1/documents/{id}/extract`, `/api/v1/projects/{id}/facts`, `/api/v1/facts/{id}/review` — document extraction and officer fact review
- `/api/v1/guidelines/{id}/index` — index verified guideline chunks for retrieval

Phase 4 AI dependencies are optional at startup. Without Gemini, Tesseract,
Sentence Transformers or Chroma, deterministic results still work and the
AI-dependent step returns a typed limitation or fallback. Development may use
`AI_EMBEDDING_BACKEND=hash`, `AI_ALLOW_HASH_EMBEDDINGS=true` and
`AI_VECTOR_STORE_BACKEND=memory`; production rejects them. Configure names and
safe placeholders are in [`backend/.env.example`](backend/.env.example).

For database-backed work, copy `.env.example` to `.env` and provide
`DATABASE_URL`. Never commit `.env`. The database commands are in
[`docs/deployment/local-development.md`](docs/deployment/local-development.md).

`APP_ENV` defaults to `production` so a missing environment can never silently
enable development behaviour. The shell reports that value in `/api/v1/health`,
so a local run without configuration displays `production`. Export
`APP_ENV=development` (or copy `.env.example`, which sets it) when you want local
runs labelled correctly. `FRONTEND_ORIGIN` accepts a comma-separated list;
`localhost` and `127.0.0.1` are different browser origins, so both loopback
spellings are allowed for Vite by default.

### Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local      # optional; defaults work for local dev
npm run dev
```

Open `http://localhost:5173`. The application requires a backend and a
provisioned officer account; there are no demo credentials and no local
password store. Without a configured Supabase project, login fails with an
actionable error.

The Phase 4 application implements login, dashboard, scoped project CRUD,
document upload/extraction and fact review, scheme discovery/detail, catalogue
comparison and persisted planning comparison, recommendations, convergence and
roadmap, deterministic compliance assessments, officer review, draft report
generation, reports and settings. Missing evidence and unavailable AI providers
are shown explicitly. Frontend configuration is limited to public `VITE_*`
values. Never put a database password, service-role key, Gemini key, or backend
secret in the frontend environment.

Frontend verification:

```powershell
cd frontend
npm run test:run   # 22 passed
npm run typecheck  # passed
npm run lint       # warnings only; exits 0
$env:VITE_API_BASE_URL = "http://localhost:8000/api/v1"
npm run build      # production build requires an API URL
```

The production build fails when `VITE_API_BASE_URL` is unset; it never silently
falls back to localhost.

## Verification commands

```powershell
# Backend API health
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_api_health.py -q

# Full backend suite (starts a disposable PostgreSQL cluster)
.\.venv\Scripts\python.exe -m pytest -q

# AI unit suite (from repository root)
cd ..
.\backend\.venv\Scripts\python.exe -m pytest -q ai/tests

# Lint (from repository root)
.\backend\.venv\Scripts\ruff.exe check backend/app backend/tests ai
.\backend\.venv\Scripts\ruff.exe check ai

# Frontend
cd frontend
npm run test:run
npm run typecheck
npm run lint
$env:VITE_API_BASE_URL = "http://localhost:8000/api/v1"
npm run build
```

Verified on 2026-12-14: **175 backend tests passed**; **143 AI tests passed, 1
skipped** (optional Sentence Transformers dependency absent); **22 frontend
tests passed**; TypeScript passed; Ruff passed; the Vite production build passed
with `VITE_API_BASE_URL` set and failed without it (the intended guard). Oxlint
exits 0 with warnings (fast-refresh exports and hook/effect advisories). The
skipped AI test is reported as skipped, not counted as a pass. The Phase 5
Workflow A/B API tests are in `backend/tests/test_17_phase5_e2e.py`.

## Documentation

Start with:

1. [`AGENTS.md`](AGENTS.md) — mandatory engineering and safety rules.
2. [`docs/installation.md`](docs/installation.md) — prerequisites, setup and
   environment variables.
3. [`docs/requirements/functional-requirements.md`](docs/requirements/functional-requirements.md)
   and [`non-functional-requirements.md`](docs/requirements/non-functional-requirements.md).
4. [`docs/requirements/user-roles.md`](docs/requirements/user-roles.md)
   and [`user-workflows.md`](docs/requirements/user-workflows.md).
5. [`docs/architecture/system-architecture.md`](docs/architecture/system-architecture.md),
   [`component-architecture.md`](docs/architecture/component-architecture.md),
   [`engine-architecture.md`](docs/architecture/engine-architecture.md),
   [`phase-4-ai-engines.md`](docs/architecture/phase-4-ai-engines.md),
   [`data-flow.md`](docs/architecture/data-flow.md),
   [`technology-stack.md`](docs/architecture/technology-stack.md), and
   [`phase-5-integration-hardening.md`](docs/architecture/phase-5-integration-hardening.md).
6. [`docs/database/er-model.md`](docs/database/er-model.md),
   [`schema.md`](docs/database/schema.md), and
   [`rls.md`](docs/database/rls.md).
7. [`docs/business-rules/rule-model.md`](docs/business-rules/rule-model.md) and
   [`data-authority-policy.md`](docs/business-rules/data-authority-policy.md).
8. [`docs/api/api-reference.md`](docs/api/api-reference.md),
   [`docs/testing/testing-guide.md`](docs/testing/testing-guide.md), and
   [`docs/troubleshooting.md`](docs/troubleshooting.md).
9. [`docs/deployment/local-development.md`](docs/deployment/local-development.md),
   [`production-deployment.md`](docs/deployment/production-deployment.md), and
   [`docs/demo/demo-guide.md`](docs/demo/demo-guide.md).

## Safety and engineering rules

- Never fabricate a scheme, eligibility condition, funding amount, deadline,
  government order, clause, or official URL.
- Only verified, effective scheme versions may produce a compliance result.
- Deterministic rules decide compliance; the LLM may extract, cite, and explain.
- Missing or conflicting evidence yields `PENDING`, `insufficient_evidence`, or
  `needs_review` — never a guess.
- Every recommendation and check must cite its source and inputs.
- Backend authorization is authoritative; UI hiding is cosmetic.
- Secrets stay in environment/secret stores; no `.env`, service-role key, or API
  key is committed.
- Do not claim a feature works unless it has been tested.

## Known limitations

- No Supabase project or cloud deployment is provisioned. Vercel/Render
  configuration is prepared but untested.
- The database and API were verified against local PostgreSQL 16.2 and injected
  auth/storage fakes, not a live Supabase project. Live login is unverified.
- Live Gemini, Tesseract OCR, Sentence Transformers embeddings and a hosted
  persistent ChromaDB disk are not provisioned. Their adapters are tested with
  fakes or synthetic fixtures; live provider/OCR/embedding persistence is
  unverified. `backend/Dockerfile` provides the Tesseract path but was not built
  locally.
- No official scheme, guideline or rule corpus is loaded. All engine tests use
  clearly labelled synthetic fixtures, so live recommendations and compliance
  results cannot yet be considered production findings.
- There is no administration API for users, geography, schemes or guidelines.
  Production reference data and officer accounts require manual provisioning.
- Frontend tokens are stored in `sessionStorage` and there is no refresh-token
  rotation; an expired token requires signing in again.
- The production build ships a single main JavaScript chunk of about 674 kB.
- Report export is a JSON snapshot; PDF/DOCX export and a background worker are
  not implemented.
- Tesseract is not installed locally; Tamil OCR quality is unmeasured.
- The project is inside OneDrive; database data and dependency folders should be
  kept out of sync to avoid file-lock and churn problems.

## Phase status

Phase 5 implementation and local integration verification are complete against
synthetic fixtures. The acceptance gate is **not fully met**: cloud deployment,
live Supabase/Gemini/OCR/embeddings, hosted Chroma persistence and an official
verified corpus remain outstanding. The application is not production-ready and
must not be presented as approving schemes or projects.

The smallest next step is to provision a Supabase project and run the deployed
smoke test in
[`docs/deployment/production-deployment.md`](docs/deployment/production-deployment.md)
§5.
