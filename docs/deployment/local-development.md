# Local Development — Database, Backend API and AI Engines

Applies to the Phase 1 database foundation, the 2026-12-11 foundation
addendum, the Phase 2 backend/API foundation, the Phase 3 officer application,
the Phase 4 AI engines and the Phase 5 integration/hardening work. The engines
are implemented and tested against synthetic fixtures. Live Gemini, Tesseract
OCR, Sentence Transformers and a persistent ChromaDB volume are not provisioned
on the reference machine; see §9 for the exact gaps. Installation is summarised
in [`../installation.md`](../installation.md), testing in
[`../testing/testing-guide.md`](../testing/testing-guide.md), and failure
handling in [`../troubleshooting.md`](../troubleshooting.md).

> **Application status:** the FastAPI app serves authentication, project,
> reference, scheme-catalogue, document, planning, compliance and report APIs
> against PostgreSQL. The React application implements the officer workflows,
> including recommendations, convergence/roadmap, document extraction, fact
> review, compliance assessment and draft report generation. Frontend and
> backend run commands are in the root [`README.md`](../../README.md).
> Production steps are in [`production-deployment.md`](production-deployment.md).

## 1. Prerequisites

| Requirement | Version | Why |
|---|---|---|
| Python | **3.12.x** | Pinned. The test-only PostgreSQL package (`pgserver`) ships wheels up to cp312; production runtime targets the same version to avoid a second interpreter. |
| PostgreSQL | 16.x | Local dev/test only. Production is Supabase PostgreSQL. |
| Node | 20.19+ / 22.12+ | Frontend shell and tests. |

The machine default is Python 3.14. Do **not** create the backend virtualenv with
it: `torch` / `sentence-transformers` / `chromadb` (Phase 4) and `pgserver`
(Phase 1 tests) do not all provide 3.14 wheels. Use `uv venv --python 3.12`.

## 2. First-time setup

```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
```

Copy `backend/.env.example` to `backend/.env` and fill in real values. Never
commit `.env`.

## 3. Start a local database

```powershell
cd backend
$url = .\.venv\Scripts\python.exe ..\scripts\dev_db.py --create-db | Select-String '^postgresql://'
$env:DATABASE_URL = $url.Line
```

The script prints a `postgresql://` URL and leaves the server running
(`cleanup_mode=None`). Data lives under
`%LOCALAPPDATA%\SchemeWise\pgdata`, deliberately **outside** the project folder:
PostgreSQL and OneDrive fight over file locks, which produces
`could not open file "./log": sharing violation` and a server that will not
start.

Stop it with:

```powershell
.\.venv\Scripts\python.exe ..\scripts\dev_db.py --stop
```

`--stop` runs `pg_ctl -w stop` and **keeps the data directory**. Starting again
later returns the same cluster on a new port; migrations and seeded rows are
still there (verified). If another process still holds a database connection the
script exits non-zero instead of pretending the server stopped.

## 4. Apply migrations and seed

```powershell
$env:DATABASE_URL = "<url from step 3>"
$env:APP_ENV = "development"

.\.venv\Scripts\python.exe -m migrations.runner status
.\.venv\Scripts\python.exe -m migrations.runner up
.\.venv\Scripts\python.exe -m migrations.runner down --steps 1     # roll back one
.\.venv\Scripts\python.exe -m migrations.runner down --all         # full rollback

.\.venv\Scripts\python.exe -m migrations.seed --env development
.\.venv\Scripts\python.exe -m app.database.healthcheck
```

Migrations apply in order. The Phase 2 additions are:

| Version | Change |
|---|---|
| `0008` | `processing_jobs` table, enums, constraints, indexes, RLS |
| `0009` | Auditors may read user display identity (read-only widening) |

Applied migrations are checksum-protected: never edit an applied file, add the
next numbered migration instead.

`migrations.seed` **refuses to run** when `APP_ENV=production`. Seeded rows are
labelled `[SYNTHETIC]` and carry `is_synthetic = true`.

`healthcheck` prints JSON and exits non-zero on failure:

```json
{
  "ok": true,
  "database": "schemewise_dev",
  "db_user": "postgres",
  "server_version": "16.2",
  "public_tables": 52,
  "migrations_applied": 9,
  "rls_helpers_present": true
}
```

`public_tables` counts the 51 application tables plus the runner's
`schema_migrations` bookkeeping table.

## 5. Run the backend API

```powershell
$env:DATABASE_URL = "<url from step 3>"
$env:APP_ENV = "development"
$env:STORAGE_BACKEND = "local"
$env:LOCAL_STORAGE_PATH = ".\data\documents"

.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- `http://localhost:8000/docs` — OpenAPI reference (29 paths, 34 operations).
- `http://localhost:8000/api/v1/health` — liveness; still works without a database.
- Without `DATABASE_URL`, the app starts a liveness-only shell and every
  database-backed route returns `503`. It never half-configures a database.
- `STORAGE_BACKEND=local` writes documents to a private directory outside
  `frontend/public`. Production rejects `local`; use `supabase`.
- `SIGNED_URL_TTL_SECONDS` (60–3600) applies to Supabase Storage signed URLs.
  The authenticated `/documents/{id}/content` route streams bytes directly and
  is scoped by project RLS.

### Authentication

Supabase Auth remains the identity provider (ADR-0001). There is **no local
password store and no local authenticator**.

- `POST /api/v1/auth/login` performs the Supabase password grant, then confirms
  the account exists in `users` and is active.
- `GET /api/v1/auth/me` returns the officer profile and grants.
- Protected routes verify the Supabase access token against JWKS, including
  signature, issuer, audience and expiry.
- `ALLOW_LOCAL_AUTH` is reserved and must remain `false`; production rejects it
  when enabled.
- Configure `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SUPABASE_JWKS_URL` (derived
  from the URL when omitted) before exercising protected routes.

The Phase 4 engine routes (`/planning/*`, `POST /compliance/assess`, assessment
reviews, report generation, document extraction/fact review and guideline
indexing) are implemented. They are lazy about external AI dependencies: without
`GEMINI_API_KEY`, Sentence Transformers, Tesseract or Chroma the deterministic
parts still work and the AI-dependent step returns a typed unavailability or a
deterministic fallback. No endpoint fabricates recommendations, citations or
check results.

## 6. Run the frontend application

The Phase 4 frontend reads the APIs above. Authentication is still the backend
Supabase password grant, so live login requires a configured Supabase project
and a matching `public.users` row; without them the login call fails closed.
The planning, comparison, convergence/roadmap, extraction/fact-review,
assessment and report screens call their real endpoints and render stored
results, citations and typed warnings. They do not fall back to fabricated demo
data.

For a development run without AI provider credentials, the backend can use the
explicit development/test fallbacks:

```powershell
$env:AI_EMBEDDING_BACKEND = "hash"
$env:AI_ALLOW_HASH_EMBEDDINGS = "true"
$env:AI_VECTOR_STORE_BACKEND = "memory"
```

Production rejects this combination. Without `GEMINI_API_KEY`, explanations use
the deterministic fallback. Without Tesseract, scanned-page OCR fails with a
typed limitation instead of inventing text.

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173
npm run test:run     # 22 Vitest tests
npm run typecheck
npm run lint
$env:VITE_API_BASE_URL = "http://localhost:8000/api/v1"
npm run build        # production builds require VITE_API_BASE_URL
```

The Vite dev server reads `frontend/.env.local` (copy
`frontend/.env.example`). `VITE_API_BASE_URL` defaults to
`http://localhost:8000/api/v1` in development, but the production build
**fails** if it is unset so a deployed bundle cannot silently call localhost.
The client uses a 15 s default timeout, 90 s for planning/assessment/report
calls, 120 s for uploads/downloads and 180 s for extraction. Never put a
backend secret in a `VITE_*` variable.

## 7. Run the backend test suite

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

The suite starts its own PostgreSQL cluster (separate data directory, separate
port) and needs no manually provisioned database. The bundled cluster's test
database is dropped and recreated per session, so the constraint fixtures are
repeatable rather than accumulating between runs. It creates a **non-superuser
login role** (`sw_test_app`, member of `sw_app`, no `BYPASSRLS`) and runs every
RLS assertion as that role — a superuser session would silently bypass every
policy and the tests would prove nothing.

Expected as of Phase 5: **175 passed** on the reference machine. The AI package
suite is run from the repository root and adds **143 passed, 1 skipped** (the
skip is the optional Sentence Transformers test). The frontend suite adds **22
Vitest tests**; run `npm run test:run` in `frontend/`. Full coverage notes are in
[`../testing/testing-guide.md`](../testing/testing-guide.md).

Supabase Auth and Storage network calls are replaced by injected
fakes/`LocalStorage`; the real token-signature paths are tested with generated
RSA keys.

```powershell
# From the repository root, using the backend virtualenv:
.\backend\.venv\Scripts\python.exe -m pytest -q ai/tests
.\backend\.venv\Scripts\ruff.exe check ai
```

To use an existing database instead, set `TEST_DATABASE_URL`. It is assumed
disposable, must be empty, and receives migrations; the fixture does not drop an
externally supplied database.

## 8. Why these dependencies (Phase 1 + Phase 2 + Phase 3 + Phase 4)

| Package | Reason |
|---|---|
| `psycopg[binary]` | Driver used by the migration runner, healthcheck and tests |
| `sqlalchemy` | Session/engine layer, ORM models and repositories |
| `pydantic-settings` | Typed configuration with `.env` loading and fail-closed defaults |
| `pytest` | Test runner |
| `pgserver` | **Development/test only.** Bundles PostgreSQL 16 so the schema and RLS policies can be proven without a cloud project or Docker |
| `fastapi`, `uvicorn` | API shell and database-backed services |
| `pyjwt`, `cryptography` | Verify Supabase RS256/ES256 access tokens against JWKS |
| `python-multipart` | Multipart document upload parsing |
| `email-validator` | Request-schema email validation |
| `httpx`, `ruff` | Test client transport and backend linting |
| `vitest`, Testing Library, jsdom | Phase 3/4 officer UI tests: routing, forms, upload validation, recommendations, convergence, compliance display, fact review |
| Tailwind, shadcn-style primitives, Axios, React Router | Officer UI presentation, routing and centralized API client |
| `pymupdf` | PDF page text extraction; scanned pages fall back to OCR |
| `pytesseract`, `Pillow` | Tesseract binding and image decoding for scanned pages |
| `chromadb` | Persistent vector store for guideline chunks (ADR-0002) |
| `langchain-core` | Prompt/document contracts shared with LangChain RAG tooling |
| `sentence-transformers` | Local embeddings; the model is configured, never downloaded silently |

The deterministic rule evaluator in `app/rules/evaluator.py` is the only writer
of compliance statuses. The AI layer extracts facts and explains stored results;
it cannot override the evaluator.

## 9. Known environment gaps

| Gap | Effect | Action |
|---|---|---|
| No Supabase project provisioned | Live Auth/Storage network integration is unverified; tests use injected fakes | Provision a Supabase project, run `0001`–`0009`, set the `SUPABASE_*` values, then smoke-test login and an upload |
| No Supabase user is provisioned | A valid Supabase login is rejected until a matching `public.users` row and `user_roles` grant exist | Create the Auth user, mirror its UUID into `users`, then grant a scoped role; see `production-deployment.md` §2 |
| No cloud deployment executed | Vercel/Render configuration is untested; production CORS, bucket and login behaviour are unproven | Follow `production-deployment.md` and record smoke-test evidence |
| Tesseract not installed | Scanned-page OCR cannot run locally; text-layer extraction still works | Install it before production OCR verification; Render needs the binary in the image |
| No Gemini API key | Live explanation/extraction calls are unverified; deterministic fallback is used | Provision a key in the backend environment and run a controlled live smoke test |
| Sentence Transformers model absent | Live semantic embeddings are unverified; hash embeddings are development/test only | Install the pinned model and record its dimension/model ID |
| No persistent Chroma volume | Production restart persistence is unverified | Accept ADR-0002, provision a disk and run an index/restart/retrieve test |
| No official scheme/guideline corpus | Recommendations and compliance run only on synthetic fixtures | Complete the data-authority verification process before production use |
| No Docker on this machine | The Docker/OCR image (`backend/Dockerfile`) is unverified | Use the `pgserver` path locally; build the image in CI/hosting |
| Project folder is inside OneDrive | `node_modules` / `.venv` sync churn; PostgreSQL refuses to run there | Keep database data outside the folder; consider excluding the project from sync |
| Production is Supabase | Local PostgreSQL has no `auth` schema, no `auth.uid()` | `app.current_user_id()` guards for that with `to_regprocedure`; verified by the test suite |

## 10. Troubleshooting

See [`../troubleshooting.md`](../troubleshooting.md) for the consolidated
startup, database, auth, upload, RAG, OCR, Gemini, frontend and deployment
troubleshooting tables.
