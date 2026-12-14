# Technology Stack

Status: Approved baseline · Applies to: SchemeWise AI (KKH-26)
Last verified: 2026-12-11

This document records the technologies the project will use, why they were
chosen, what is installed today, and what is deliberately deferred. A technology
change requires a documented reason and project-owner approval.

## 1. Stack summary

| Layer | Technology | Version policy | Installed now? |
|---|---|---|---|
| Frontend runtime | React | 19.x | Yes |
| Frontend language | TypeScript (strict) | 7.0.x | Yes |
| Build tool | Vite | 8.x | Yes |
| Styling | Tailwind CSS | 3.4.x | Yes |
| UI primitives | shadcn/ui conventions + Radix Slot + CVA | current | Foundation primitives only |
| Routing | React Router | 7.x | Yes |
| HTTP client | Axios | 1.x | Yes |
| Icons | Lucide React | 1.x | Yes |
| Frontend tests | Vitest 5 + Testing Library 16 + jsdom 31 | current | Yes |
| Backend language | Python | 3.12.x | Yes (venv) |
| API framework | FastAPI | 0.167.x installed | Yes |
| ASGI server | Uvicorn | 0.56.x installed | Yes |
| Validation | Pydantic v2 + pydantic-settings | 2.x | Yes |
| ORM / DB access | SQLAlchemy | 2.x | Yes (healthcheck) |
| DB driver | psycopg | 3.x | Yes |
| Database | Supabase PostgreSQL | PostgreSQL 15/16-compatible | Local PostgreSQL 16.2 verified |
| File storage | Supabase Storage | managed | Not provisioned |
| Authentication | Supabase Auth + JWKS verification | managed | Design only |
| LLM | Gemini API | pinned by model ID | Adapter implemented; live key not provisioned |
| RAG orchestration | LangChain | pinned per release | `langchain-core` contracts integrated; retrieval adapter tested |
| Embeddings | Hugging Face Sentence Transformers | pinned per release | Adapter implemented; package/model not installed locally |
| Vector store | ChromaDB | persistent directory | Adapter implemented; production volume not provisioned |
| PDF extraction | PyMuPDF | current | Implemented and tested with synthetic PDFs |
| OCR | Tesseract | system binary | Adapter implemented; binary not installed locally |
| Frontend hosting | Vercel | managed | Not provisioned |
| Backend hosting | Render | managed | Not provisioned |
| Source control | GitHub | — | Local git repository |

## 2. Why these technologies

### 2.1 Frontend

- **React + TypeScript** — required stack; component model fits role-specific
  workflows; strict typing reduces API contract drift.
- **Vite** — fast local feedback and a static build suitable for Vercel.
- **Tailwind CSS 3.4** — utility styling with a small, auditable design system.
  Tailwind 4 is intentionally not adopted yet: the current shadcn-style
  primitives and PostCSS pipeline are stable on 3.4, and a major-version upgrade
  is a separate, testable change. The restriction is recorded so it is not a
  silent divergence.
- **shadcn/ui conventions** — accessible Radix primitives, `class-variance-authority`,
  and a `cn()` utility. Components are copied into the repository (not a runtime
  dependency), so the design system remains owned by the project.
- **React Router** — route-level code splitting and protected-route composition.
- **Axios** — centralized client, interceptors for token refresh, consistent
  error normalization.
- **Vitest + Testing Library** — same Vite pipeline; component and route tests
  without a second build system.

### 2.2 Backend

- **FastAPI** — typed request/response models, OpenAPI generation, async-capable
  endpoints, straightforward dependency injection for auth and DB sessions.
- **Pydantic v2** — validation at the HTTP boundary and typed configuration.
- **SQLAlchemy 2** — explicit transaction and session control, compatible with
  PostgreSQL and testable repositories.
- **psycopg 3** — modern PostgreSQL driver used by migrations, health checks, and
  SQLAlchemy.
- **Uvicorn** — ASGI server for local development and Render.

The backend is intentionally layered: routes → services → repositories. The
database foundation (migrations, RLS, tests) predates the API and remains the
system of record.

### 2.3 Database and storage

- **Supabase PostgreSQL** — managed PostgreSQL with backups, RLS, and a
  connection pooler. The schema is plain PostgreSQL and was verified against a
  local PostgreSQL 16.2 cluster, not assumed to work on Supabase.
- **Supabase Storage** — private document buckets with short-lived signed URLs.
- **No local production state** — the API host is stateless; documents and
  vectors live in managed/persistent storage.

### 2.4 AI and retrieval

- **Gemini API** — extraction and explanation only. It cannot set compliance
  statuses or approve a project.
- **LangChain** — orchestration for retrieval and prompt chains, pinned to a
  tested version. It is not a source of business rules.
- **Sentence Transformers** — local embeddings for guideline passages; the model
  name and dimension are stored with each chunk.
- **ChromaDB** — vector index with metadata filters. PostgreSQL remains the
  canonical text/citation store; Chroma is rebuildable (ADR-0002).
- **PyMuPDF + Tesseract** — text extraction and OCR. OCR is used only for pages
  whose text layer is insufficient, and the method is recorded per page.

## 3. Runtime and local prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Node.js | 20.19+ or 22.12+ (26.x used locally) | Vite 8 requires a modern Node runtime |
| npm | 10+ | Lockfile committed |
| Python | 3.12.x | Do not use 3.14: `torch`/`sentence-transformers`/`chromadb` and `pgserver` wheel availability is not guaranteed |
| PostgreSQL | 16.x for local tests | Production is Supabase PostgreSQL |
| Tesseract | 5.x | System binary; not bundled by pip |
| Git | 2.40+ | Monorepo |

The project folder is inside OneDrive on the current development machine.
`node_modules` and `.venv` should be excluded from sync, and PostgreSQL data
must live outside the synced folder to avoid file-lock errors.

## 4. Environment variables

### 4.1 Backend (`backend/.env`)

| Variable | Required now | Purpose |
|---|---|---|
| `APP_ENV` | Yes | `development`, `test`, or `production`; defaults to production |
| `API_V1_PREFIX` | No | Defaults to `/api/v1` |
| `SECRET_KEY` | Reserved | Not consumed by Phase 2 code; placeholder only in `.env.example` |
| `FRONTEND_ORIGIN` | Yes for CORS | Comma-separated allowed origins. Both `localhost:5173` and `127.0.0.1:5173` are distinct browser origins and are allowed by default |
| `DATABASE_URL` | Yes for DB features | PostgreSQL connection string |
| `TEST_DATABASE_URL` | Tests only | Disposable database |
| `SUPABASE_URL` | Yes for auth | Project URL; also derives the expected issuer |
| `SUPABASE_ANON_KEY` | Yes for login | Public anon key (also used by frontend) |
| `SUPABASE_JWKS_URL` | Yes for token verification | Derived from `SUPABASE_URL` when omitted |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-only, restricted | Migrations/labelled ingestion only |
| `JWT_AUDIENCE` | No | Expected token audience, default `authenticated` |
| `AUTH_TIMEOUT_SECONDS` | No | Supabase Auth request timeout, default 10 |
| `ALLOW_LOCAL_AUTH` | Reserved | No local authenticator exists; production rejects `true` |
| `STORAGE_BACKEND` | Yes for uploads | `supabase` (default) or `local`; production rejects `local` |
| `LOCAL_STORAGE_PATH` | Local only | Private development/test directory |
| `SUPABASE_STORAGE_BUCKET` | No | Default `project-documents` |
| `SIGNED_URL_TTL_SECONDS` | No | 60–3600, default 900 |
| `GEMINI_API_KEY` | Live AI only | Server-side secret; never logged, returned or exposed to the frontend |
| `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES` | No | Pinned model and bounded retry policy |
| `AI_EMBEDDING_BACKEND`, `AI_EMBEDDING_MODEL`, `AI_EMBEDDING_DIMENSION` | Production | `sentence_transformers` required in production; `hash` is development/test only |
| `AI_VECTOR_STORE_BACKEND`, `CHROMA_PERSIST_DIRECTORY`, `CHROMA_COLLECTION` | Production | Chroma required in production; persistent host path |
| `AI_ALLOW_HASH_EMBEDDINGS` | Development/test | Must be `false` in production |
| `AI_RETRIEVAL_TOP_K`, `AI_RETRIEVAL_MIN_SCORE` | No | Retrieval size and minimum similarity |
| `AI_OCR_ENABLED`, `AI_OCR_LANGUAGES`, `TESSERACT_COMMAND` | OCR | Tesseract binary path and language set |
| `AI_MAX_PDF_PAGES`, `AI_MAX_PAGE_CHARACTERS` | No | Extraction resource bounds |
| `AI_CHUNK_CHARS`, `AI_CHUNK_OVERLAP_CHARS` | No | Guideline chunk sizing |
| `MAX_UPLOAD_BYTES` | Yes for uploads | Default 25 MB; must not exceed the database ceiling |

### 4.2 Frontend (`frontend/.env`)

Only `VITE_*` variables are exposed to the browser. **Never** put a database
password, service-role key, Gemini key, or backend secret in one.

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend API base, e.g. `http://localhost:8000/api/v1` |
| `VITE_APP_ENV` | Display/build environment label |
| `VITE_SUPABASE_URL` | Reserved for Phase 2/3; public project URL |
| `VITE_SUPABASE_ANON_KEY` | Reserved; public anon key only |

## 5. Deployment topology

```mermaid
flowchart LR
    U["Officer browser"] -->|HTTPS| V["Vercel<br/>React static build"]
    V -->|Axios + bearer JWT| R["Render<br/>FastAPI"]
    R -->|SQLAlchemy, RLS| P["Supabase PostgreSQL"]
    R -->|private objects / signed URLs| S["Supabase Storage"]
    R -->|JWKS verification| A["Supabase Auth"]
    R -->|vectors| C["ChromaDB persistent disk"]
    R -->|extraction/explanation| G["Gemini API"]
```

| Component | Host | Persistence/caveat |
|---|---|---|
| Frontend | Vercel | Stateless static assets |
| Backend | Render | Stateless; no local writes outside temp |
| Database | Supabase | Backups/restore must be tested before demo |
| Documents | Supabase Storage | Private bucket; signed URL TTL ≤ 15 min |
| Vectors | ChromaDB | Requires persistent disk; index rebuildable |
| Auth | Supabase Auth | Network dependency at sign-in |

## 6. Versioning and dependency policy

1. Pin major versions in `package.json`, `requirements.txt`, and lockfiles.
2. Add a dependency only with a reason, owner, and security review.
3. Do not add a second library for a capability already present.
4. Security fixes may update patch/minor versions; a major upgrade requires an
   ADR and regression tests.
5. The AI model ID, prompt version, and embedding model are configuration values
   recorded with each run; changing one is a traceable event.
6. Production and development use separate secrets and database projects.

## 7. Deferred integrations and verification gates (Phase 4 implementation)

| Capability | State | Remaining gate |
|---|---|---|
| Gemini calls | Adapter implemented and unit-tested with fakes | Provision a key and run a controlled live smoke test |
| LangChain pipelines | `langchain-core` contracts and retrieval integration implemented | Broader corpus RAG evaluation with official documents |
| Sentence Transformers | Adapter implemented; optional test skipped because package/model is absent | Install the pinned model and verify dimension/model metadata |
| ChromaDB persistence | Adapter implemented and tested with synthetic chunks | Accept ADR-0002 and provision a persistent production volume |
| PyMuPDF extraction | Implemented and tested with synthetic text-layer PDFs | Verify with real official PDFs |
| Tesseract OCR | Adapter and failure paths implemented | Install the binary and verify scanned-page OCR end to end |
| Supabase Auth | Implemented in Phase 2 | Live project smoke test (JWKS verification and negative paths are tested) |
| Supabase Storage | Implemented in Phase 2 | Live bucket policy and signed URL smoke test |
| Report export (PDF/DOCX) | JSON snapshot report implemented | Format decision and PDF/DOCX export tests |
| Background worker | Not implemented | `processing_jobs` table exists; no worker consumes the queue |

## 8. Alternatives considered

| Alternative | Decision |
|---|---|
| Next.js instead of Vite + React | Rejected for now: the mandated stack is React + React Router; no SSR requirement is established |
| Redux instead of local state + server cache | Rejected for foundation: no global client state is justified yet; revisit when workflows demand it |
| Alembic instead of the SQL migration runner | Rejected: RLS, triggers, and column grants are SQL-first; the runner already verifies checksums and reversibility |
| pgvector instead of ChromaDB | Rejected because the mandated stack requires ChromaDB; recorded as a fallback in ADR-0002 if Render persistence is unworkable |
| Backend-issued passwords/JWT | Rejected; Supabase Auth is the accepted identity provider (ADR-0001) |
| Floating-point money | Rejected; use `numeric(14,2)` / `Decimal` |
| LLM-as-rule-engine | Rejected; deterministic evaluator only |

## 9. Local verification commands

Backend (from `backend/`):

```powershell
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Frontend (from `frontend/`):

```powershell
npm install
npm run dev
```

Tests:

```powershell
# backend
.\.venv\Scripts\python.exe -m pytest tests -q

# frontend
npm run test -- --run
npm run build
npm run lint
```

The exact results of the foundation run are reported in the phase completion
report; a command being documented here is not evidence that it passed.
