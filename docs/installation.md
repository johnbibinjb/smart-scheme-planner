# Installation and Environment Setup

Applies to local development and test environments. Production deployment is in
[`deployment/production-deployment.md`](deployment/production-deployment.md).

## 1. Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Python | **3.12.x** | Backend, migrations, AI package, tests |
| `uv` | current | Creates the backend virtualenv |
| Node.js | 20.19+ / 22.12+ | Frontend and Vitest |
| PostgreSQL | 16.x | Local database (or let the test suite start its own) |
| Tesseract | 5.x | Scanned-page OCR only; text-layer PDFs work without it |

Python 3.14 is not supported by all wheels used here (`pgserver`, `torch`,
`chromadb`). Create the virtualenv explicitly with Python 3.12.

## 2. Backend

```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
copy .env.example .env
```

Edit `backend/.env` with local values. Never commit it. `APP_ENV` defaults to
`production`; set `APP_ENV=development` for local work and
`STORAGE_BACKEND=local` with `LOCAL_STORAGE_PATH=.\data\documents` unless a
Supabase project is configured.

Start a disposable local database and apply migrations:

```powershell
$url = .\.venv\Scripts\python.exe ..\scripts\dev_db.py --create-db | Select-String '^postgresql://'
$env:DATABASE_URL = $url.Line
$env:APP_ENV = "development"

.\.venv\Scripts\python.exe -m migrations.runner up
.\.venv\Scripts\python.exe -m migrations.seed --env development
.\.venv\Scripts\python.exe -m app.database.healthcheck
```

Run the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- `http://localhost:8000/api/v1/health` — liveness
- `http://localhost:8000/docs` — OpenAPI (29 paths / 34 operations)

The seed is synthetic and labelled `[SYNTHETIC]`. `migrations.seed` refuses to
run when `APP_ENV=production`.

Without `DATABASE_URL`, the process starts a liveness-only shell and
database-backed routes return `503`; it never half-connects a database.

## 3. Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Open `http://localhost:5173`. Login requires the backend plus a Supabase user
mirrored in `public.users` with an active role grant. There are no demo
credentials and no local password store.

`VITE_API_BASE_URL` defaults to `http://localhost:8000/api/v1` in development.
Production builds **fail** when it is unset, so a deployed bundle can never
silently call localhost.

## 4. Environment variables

Full names and safe placeholders are in
[`backend/.env.example`](../backend/.env.example) and
[`frontend/.env.example`](../frontend/.env.example).

### Backend groups

| Group | Variables |
|---|---|
| Application | `APP_ENV`, `API_V1_PREFIX`, `FRONTEND_ORIGIN`, `SECRET_KEY` (reserved) |
| Database | `DATABASE_URL`, `TEST_DATABASE_URL` |
| Supabase Auth | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWKS_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_AUDIENCE`, `AUTH_TIMEOUT_SECONDS`, `ALLOW_LOCAL_AUTH` |
| Storage | `STORAGE_BACKEND`, `LOCAL_STORAGE_PATH`, `SUPABASE_STORAGE_BUCKET`, `SIGNED_URL_TTL_SECONDS` |
| Embeddings/vector | `AI_EMBEDDING_BACKEND`, `AI_EMBEDDING_MODEL`, `AI_EMBEDDING_DIMENSION`, `AI_EMBEDDING_BATCH_SIZE`, `AI_VECTOR_STORE_BACKEND`, `AI_ALLOW_HASH_EMBEDDINGS`, `CHROMA_PERSIST_DIRECTORY`, `CHROMA_COLLECTION`, `AI_CHUNK_CHARS`, `AI_CHUNK_OVERLAP_CHARS`, `AI_RETRIEVAL_TOP_K`, `AI_RETRIEVAL_MIN_SCORE` |
| Gemini | `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`, `GEMINI_MAX_OUTPUT_TOKENS` |
| PDF/OCR | `AI_MAX_PDF_PAGES`, `AI_MAX_PAGE_CHARACTERS`, `AI_OCR_ENABLED`, `AI_OCR_LANGUAGES`, `TESSERACT_COMMAND` |
| Uploads | `MAX_UPLOAD_BYTES` (must not exceed the database ceiling of 26,214,400 bytes) |

### Frontend

Only public values belong here:

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_APP_ENV=development
```

Never place `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`,
`SECRET_KEY` or any backend secret in a `VITE_*` variable.

### Development AI fallbacks

```powershell
$env:AI_EMBEDDING_BACKEND = "hash"
$env:AI_ALLOW_HASH_EMBEDDINGS = "true"
$env:AI_VECTOR_STORE_BACKEND = "memory"
```

This combination is rejected in production. Without Gemini, Tesseract, Sentence
Transformers or Chroma, deterministic results still work and the affected step
returns a typed limitation instead of fabricated output.

## 5. First verification

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_api_health.py -q

cd ..\frontend
npm run test:run
npm run typecheck

cd ..\backend
.\.venv\Scripts\python.exe -m pytest -q
```

Full commands, counts and failure interpretation are in
[`testing/testing-guide.md`](testing/testing-guide.md). Common startup problems
are in [`troubleshooting.md`](troubleshooting.md).
