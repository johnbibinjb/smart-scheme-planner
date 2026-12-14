# Troubleshooting

Start with the request ID from the error envelope (`error.request_id`, also in
the `X-Request-ID` response header) and the backend log line for that ID. Never
paste tokens, passwords, document text or secrets into an issue.

## 1. Startup and configuration

| Symptom | Likely cause | Fix |
|---|---|---|
| Log says *Full application configuration is incomplete; starting the liveness-only shell* | `DATABASE_URL` or another required setting is missing | Copy `backend/.env.example` to `backend/.env`, set `DATABASE_URL`, restart |
| Database routes return `503` | Liveness-only shell (above) | Same |
| `DATABASE_URL is not set` at startup | No database configuration | Set it in the environment or `.env` |
| `ALLOW_LOCAL_AUTH must not be enabled in production` | Production config has local auth enabled | Keep `ALLOW_LOCAL_AUTH=false` |
| Production rejects local storage | `STORAGE_BACKEND=local` | Use `STORAGE_BACKEND=supabase` in production |
| Production rejects hash embeddings or the in-memory store | `AI_EMBEDDING_BACKEND=hash` or `AI_VECTOR_STORE_BACKEND=memory` | Use `sentence_transformers` and `chroma` in production |

`APP_ENV` defaults to `production`. Set `APP_ENV=development` for a local run so
`/api/v1/health` reports the correct environment and development-only fallbacks
are permitted.

## 2. Database and migrations

| Symptom | Cause | Fix |
|---|---|---|
| `role "sw_app" does not exist` | Migrations not applied | `python -m migrations.runner up` |
| `migrations_applied: 0` | Wrong database in `DATABASE_URL` | Check the URL path; each database has its own `schema_migrations` |
| `permission denied for table …` | Runtime login is not a member of `sw_app` | Grant membership to the runtime role |
| `could not open file "./log": sharing violation` | PostgreSQL data directory inside OneDrive | Use the default `%LOCALAPPDATA%\SchemeWise\pgdata` path via `scripts/dev_db.py` |
| Tests hang | A session holds a lock while DDL runs elsewhere | Test connections set `lock_timeout=5000`; rerun and read the timeout error |
| `new row violates row-level security policy` | A write happened outside the evaluator context or outside the officer's scope | Do not bypass RLS; planning/assessment services must use `evaluator_write_context`. Include the request ID when reporting |
| Migration checksum failure | An applied migration file was edited | Restore the file; add a new numbered migration for the change |

## 3. Authentication and authorization

| Symptom | Cause | Fix |
|---|---|---|
| `401 invalid_token` | Missing/expired token, wrong issuer/audience, or JWKS unreachable | Check `SUPABASE_URL`, `JWT_AUDIENCE`, `SUPABASE_JWKS_URL`; sign in again |
| Login returns `503 auth_not_configured` | `SUPABASE_URL` or `SUPABASE_ANON_KEY` missing | Set both, restart, retry |
| Login returns `403` after a correct password | No active `public.users` row or no role grant for the Supabase UUID | Mirror the user UUID into `users` and grant a scoped role |
| `429` on login | Provider rate limit | Wait and retry; do not loop |
| `403 permission_denied` on report generation | Role lacks `reports:generate` | Use an authorised officer; backend remains authoritative |
| Project/document invisible (`404`) | Outside the officer's geographic scope | Verify the project's district/block/panchayat and the role grant |

There is no local password store and no self-registration. Do not add a
development bypass to a shared environment.

## 4. Uploads and documents

| Symptom | Cause | Fix |
|---|---|---|
| `413` or upload rejected before parsing | File exceeds `MAX_UPLOAD_BYTES` or the 26,214,400-byte database ceiling | Reduce the file; do not raise the database ceiling without review |
| `422` unsupported document type | DPR must be PDF; extension, declared MIME, magic bytes and structure are checked | Export a real PDF |
| Upload succeeds but download fails | Storage backend not configured or local path unwritable | Set `STORAGE_BACKEND` / `LOCAL_STORAGE_PATH`; check directory permissions |
| `503 storage_unavailable` | Supabase Storage unreachable or bucket missing | Create the private bucket and verify `SUPABASE_*` values |
| Extraction returns `503 ai_not_configured` | No AI runtime configured | Configure the AI runtime or use the text-layer/heuristic path; do not expect fabricated facts |

Uploads are read in bounded chunks. A large file is not loaded twice into memory.

## 5. Retrieval, embeddings and ChromaDB

| Symptom | Cause | Fix |
|---|---|---|
| Recommendations have no citations | No indexed guideline, embeddings unavailable, or no verified/effective version | Index the verified guideline with `POST /guidelines/{id}/index`; check embedding configuration |
| “Guideline retrieval is unavailable” | Embeddings or vector store not configured | Set `AI_EMBEDDING_BACKEND`, model and `AI_VECTOR_STORE_BACKEND=chroma` |
| “retrieved citation(s) referenced guideline clauses that are no longer stored” | Vector index outlived its database rows | Re-index the current verified guideline versions; the API excludes the stale citations instead of writing invalid rows |
| `503` from guideline indexing | Embedding model or vector store unavailable | Install/configure the pinned model and verify the Chroma directory is writable |
| Chunks disappear after a Render restart | No persistent disk on the service | Mount a persistent disk and set `CHROMA_PERSIST_DIRECTORY` under it (see ADR-0002) |
| Permission denied writing Chroma | Mount path not writable by the service user | Check disk ownership/mount path; use the documented Docker/entrypoint or a writable path |
| Duplicate/stale chunks | Re-indexed without replacement | Call the index endpoint with `replace_existing=true` |

ChromaDB is a rebuildable index, not the source of truth. Canonical chunk rows
remain in PostgreSQL; re-indexing rebuilds the vector store.

## 6. OCR and Gemini

| Symptom | Cause | Fix |
|---|---|---|
| “Tesseract OCR is not installed” | Binary missing (native Render runtime does not include it) | Install Tesseract locally, or deploy `backend/Dockerfile`; otherwise set `AI_OCR_ENABLED=false` and use text-layer PDFs |
| OCR text is poor | Scan quality/language pack | Use a clean scan and the correct `AI_OCR_LANGUAGES` pack; Tamil quality is unmeasured |
| Gemini timeout | Provider latency or too many retries | Reduce `GEMINI_MAX_RETRIES`/`GEMINI_TIMEOUT_SECONDS`; deterministic results still work |
| Gemini quota/429 | Provider quota exhausted | Back off, rotate the key through the secret store, never hard-code it |
| Gemini returns invalid JSON | Model drift or safety block | The adapter raises a typed limitation and the deterministic fallback is used; record the model and prompt version |
| Extraction produces no facts | No Gemini key and the heuristic found no supported values | Review the DPR text layer; officer corrections are always possible |
| No explanations in planning | Gemini not configured | Set `GEMINI_API_KEY`; the relevance note and deterministic explanation remain |

The LLM never decides `PASS`/`FAIL`/`PENDING`. If a response suggests otherwise,
treat it as a defect.

## 7. Frontend

| Symptom | Cause | Fix |
|---|---|---|
| Build fails: `VITE_API_BASE_URL is required for production builds` | Production build without an API URL | Set `VITE_API_BASE_URL` in the Vercel project (or shell) before building |
| App calls `localhost` in production | Impossible with the current guard; an old bundle is deployed | Redeploy with the environment variable set |
| Login screen returns “API is not reachable” | Backend down, wrong URL, or CORS rejected | Check `/api/v1/health`, `VITE_API_BASE_URL`, and `FRONTEND_ORIGIN` |
| CORS error in browser console | Origin not in the exact allow-list | Add the exact Vercel origin (scheme + host, no trailing slash) and restart |
| Request times out at 15 s | A long-running endpoint was called without its extended timeout | Planning/assessment use 90 s, upload 120 s, extraction 180 s; report a missing timeout as a defect |
| Token expires mid-session | No refresh-token rotation | Sign in again; a refresh flow requires security review |
| Direct route returns a host 404 | SPA rewrite missing | Verify `frontend/vercel.json` rewrites |
| UI hides an action the user expects | Capability/role difference | Backend authorization is authoritative; check the role grant |

## 8. Deployment

| Symptom | Cause | Fix |
|---|---|---|
| Render service restarts lose guideline chunks | Ephemeral filesystem | Add a persistent disk mounted at `/var/data` and set `CHROMA_PERSIST_DIRECTORY=/var/data/chroma` |
| Render build runs out of memory | `torch`/`sentence-transformers` exceed the free instance | Use a larger instance or keep AI retrieval disabled and document the limitation |
| Tesseract missing on Render | Native runtime has no system packages | Deploy `backend/Dockerfile` (Docker runtime) or disable OCR |
| Health check passes but API calls fail | Liveness-only shell or CORS | Read startup logs and check `FRONTEND_ORIGIN` |
| Vercel build succeeds but app cannot reach API | Wrong `VITE_API_BASE_URL` or backend cold start | Correct the URL; retry after the service wakes |
| Migration rollback needed | A bad migration was applied | Use `migrations.runner down --steps <n>` only with a reviewed, backed-up database |

## 9. Collecting a useful report

Include:

1. The request ID and UTC timestamp.
2. The endpoint and HTTP status.
3. The error `code` and message (no token, password or document text).
4. Whether the database, Gemini, Tesseract, embeddings or Chroma were configured.
5. The last relevant backend log lines.

Never include `.env` contents, JWTs, service-role keys, Gemini keys or personal
data from uploaded documents.
