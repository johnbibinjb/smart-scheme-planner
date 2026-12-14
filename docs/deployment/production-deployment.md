# Production Deployment — Vercel, Render and Supabase

Applies to the complete application: Supabase PostgreSQL/Auth/Storage, the
FastAPI backend with the Phase 4 AI engines, and the React frontend.
**Status: configuration prepared, deployment not executed.** No Vercel, Render
or Supabase project is provisioned in this repository, so every step below
remains unverified until an owner with credentials runs it.

## 1. Topology

```text
Browser
  │ HTTPS
  ├── Vercel static SPA (frontend/dist)
  │       └── VITE_API_BASE_URL ──► Render FastAPI service
  │                                      ├── Supabase PostgreSQL (DATABASE_URL)
  │                                      ├── Supabase Auth (login, JWKS)
  │                                      ├── Supabase Storage (private documents)
  │                                      ├── Gemini API (extract/explain only)
  │                                      └── ChromaDB on a persistent disk
  └── Supabase Auth password grant, proxied by the backend
```

- The browser only talks to the frontend origin and the Render API origin.
- Supabase keys and the Gemini key never enter the frontend bundle.
- Documents stay in a private bucket; `/api/v1/documents/{id}/content` streams
  bytes after project RLS checks.
- PostgreSQL is canonical for guideline clauses/chunks; ChromaDB is a rebuildable
  vector index (ADR-0002). Losing the index does not lose canonical data.

## 2. Supabase project

1. Create a Supabase project and record:
   - project URL (`https://<ref>.supabase.co`)
   - anon key and service-role key (server only)
   - direct PostgreSQL connection string with `sslmode=require`; if Render
     cannot reach the IPv6-only direct endpoint, use the Supavisor
     **session-mode** pooler string. Transaction mode is less suitable for
     SQLAlchemy sessions and migrations.
2. Run all migrations from `backend/`:

   ```powershell
   $env:APP_ENV = "production"
   $env:DATABASE_URL = "<direct postgres connection string>"
   .\.venv\Scripts\python.exe -m migrations.runner up
   .\.venv\Scripts\python.exe -m migrations.runner status
   ```

   Never run `migrations.seed` in production; it refuses, and synthetic data
   must not appear in a production decision workflow.

3. Create a **private** Storage bucket named `project-documents` (or set
   `SUPABASE_STORAGE_BUCKET`). Do not add a public read policy.

4. Provision roles:

   ```sql
   insert into roles (code, name) values
     ('admin', 'Administrator'),
     ('district_officer', 'District Officer'),
     ('block_officer', 'Block Officer'),
     ('panchayat_officer', 'Panchayat Officer'),
     ('auditor', 'Auditor')
   on conflict (code) do nothing;
   ```

5. Provision verified geography and departments from official sources. Do not
   copy synthetic development geography into production. This remains an
   explicit data-provisioning blocker.

6. Provision each officer in Supabase Auth, mirror the UUID into `users`, and
   grant a scoped role:

   ```sql
   insert into users (id, email, full_name)
   values ('<auth-user-uuid>', 'officer@example.gov.in', 'Officer Name');

   insert into user_roles (user_id, role_id, scope_type, district_id)
   select '<auth-user-uuid>', r.id, 'district', '<verified-district-uuid>'
   from roles r where r.code = 'district_officer';
   ```

## 3. Render backend

The blueprint is [`render.yaml`](../../render.yaml). It uses Render's native Python
runtime, a 1 GB persistent disk mounted at `/var/data`, and production AI
settings.

1. Create a Render Blueprint rooted at this repository.
2. Select an instance with enough memory for `torch`/`sentence-transformers`
   (2 GB minimum; free instances are not suitable and cannot attach disks).
3. Supply the `sync: false` values:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | Supabase PostgreSQL string with SSL; session-mode pooler if required |
   | `FRONTEND_ORIGIN` | Exact Vercel origin, for example `https://schemewise.vercel.app` |
   | `SUPABASE_URL` | `https://<ref>.supabase.co` |
   | `SUPABASE_ANON_KEY` | Supabase anon key |
   | `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role key — server only |
   | `GEMINI_API_KEY` | Gemini key, or leave empty for deterministic fallback |

4. Blueprint-managed settings:
   - `APP_ENV=production`, `STORAGE_BACKEND=supabase`,
     `ALLOW_LOCAL_AUTH=false`, private bucket, 25 MiB upload ceiling.
   - `AI_EMBEDDING_BACKEND=sentence_transformers`,
     `AI_VECTOR_STORE_BACKEND=chroma`,
     `CHROMA_PERSIST_DIRECTORY=/var/data/chroma`,
     `HF_HOME=/var/data/huggingface` (model cache survives restarts).
   - `AI_OCR_ENABLED=false` because the native runtime has no Tesseract binary.
     Text-layer PDFs still extract; scanned pages return a typed limitation.
   - Gemini `30 s` per attempt with `1` retry. The timeout is per attempt, not a
     total deadline; `30 s × 2` plus backoff stays below Render's ~100 s request
     limit. Long extraction and planning calls use extended frontend timeouts.

### Enabling OCR with Docker

[`backend/Dockerfile`](../../backend/Dockerfile) installs `tesseract-ocr` and
`tesseract-ocr-eng`. It has **not been built locally** (Docker is unavailable on
the reference machine). To use it:

1. Change the Render service to a Docker runtime with repository-root context:
   `dockerfilePath: ./backend/Dockerfile`, `dockerContext: .`.
2. Set `AI_OCR_ENABLED=true` and `TESSERACT_COMMAND=tesseract`.
3. Verify the image builds, Tesseract runs, and the persistent disk remains
   writable before relying on OCR.
4. If the service runs as a non-root user, confirm the mounted disk is writable;
   Render mounts disks with host ownership.

### Persistent ChromaDB

Render's default filesystem is ephemeral. ADR-0002 requires a persistent disk:

- Mount a disk at `/var/data` and keep `CHROMA_PERSIST_DIRECTORY` beneath it.
- Persist the Hugging Face cache (`HF_HOME`) so model weights are not
  re-downloaded on every deploy.
- The local adapter-reopen test proves the Chroma directory contract only.
  Hosted restart persistence must still be smoke-tested (index a guideline,
  restart the service, retrieve it).
- If the disk is lost, re-index verified guidelines; do not fabricate citations.

### Health and CORS

- `https://<render-service>/api/v1/health` must return `200`, `status: "ok"`,
  `environment: "production"`.
- Without `DATABASE_URL` the service starts a liveness-only shell and
  database-backed routes return `503`; check the startup warning.
- CORS is an exact allow-list. `http://localhost:5173` in production is a
  misconfiguration. Update `FRONTEND_ORIGIN` for a custom domain.

## 4. Vercel frontend

1. Import the repository; set **Root Directory** to `frontend`.
2. `frontend/vercel.json` supplies the Vite build, `dist`, SPA fallback and
   baseline security headers.
3. Add the environment variable:

   | Variable | Value |
   |---|---|
   | `VITE_API_BASE_URL` | `https://<render-service>/api/v1` |

   The production build **fails** when this is missing; a deployed bundle cannot
   silently call localhost. Never add backend secrets to Vercel.

4. Deploy and confirm direct navigation to `/projects`, `/schemes` or
   `/compliance/<id>` returns the SPA.
5. The bundle is one chunk of about 675 kB (191 kB gzip). Code splitting is a
   later optimization.

## 5. Smoke test after first deployment

| Check | Expected |
|---|---|
| `GET /api/v1/health` | `200`, `status: "ok"`, `environment: "production"` |
| `GET /docs` | OpenAPI lists **29 paths / 34 operations** |
| Login with a provisioned officer | Dashboard loads with name and roles |
| Login with an unprovisioned Supabase user | Rejected with the provisioning message |
| Auditor opens `/projects/new` | Access denied in UI; backend still authoritative |
| Officer creates a draft project | Persists and appears in the scoped list |
| Officer uploads a PDF DPR | Private bucket write; authenticated download works |
| Upload a PNG as a DPR | Rejected before and after the API call |
| Upload a file over 25 MiB | Rejected with `413`/validation error |
| Planning recommendation | Stored run; citations when indexed; typed warning when not |
| Convergence without a verified rule | `insufficient_evidence`; never permitted by default |
| Document extraction | Text layer extracted; scanned OCR only when Tesseract is available |
| Compliance assessment | `PASS`/`FAIL`/`PENDING`, evidence, missing items |
| Report generation | Draft snapshot with checksum; auditor denied |
| Index a guideline, restart Render, retrieve | Chunks persist on the disk |
| Unknown route | In-app not-found page, not a Vercel 404 |
| CORS | Vercel origin succeeds; any other origin fails |

## 6. Known deployment blockers

| Blocker | Effect | Required action |
|---|---|---|
| No cloud projects or credentials | Nothing deployed or smoke-tested | Provision Supabase/Render/Vercel and run section 5 |
| No official geography/department data | Project creation cannot be completed in production | Load verified official reference data |
| No administration API | Roles/users/grants are manual SQL | Provision carefully; add reviewed admin workflows later |
| No official scheme/guideline corpus | Catalogue is empty and engines cannot cite real guidelines | Complete the data-authority process |
| No live Gemini key | Explanations/extraction use deterministic fallback | Provision the key and run a controlled live test |
| No Tesseract on native Render | Scanned pages cannot be read | Deploy the Dockerfile or accept the typed limitation |
| Dockerfile not built locally | Docker/OCR path unverified | Build and test it in the deployment pipeline |
| Persistent disk not provisioned | Chroma chunks can disappear on restart | Attach a paid disk and restart-test retrieval |
| No hosting credentials | Live auth, storage, CORS and quotas unverified | Run section 5 and record evidence |
| No browser E2E suite | UI-to-API flow is verified only at the API layer | Add Playwright or equivalent |
| No backup/restore drill | Recovery is unproven | Configure Supabase backups and test restore |
| Report export is JSON only | No PDF/DOCX artifact | Decide an approved export format and add tests |

## 7. Rollback

- **Vercel:** promote the previous deployment. `vercel.json` changes are
  forward-only and need no database rollback.
- **Render:** deploy the previous image/commit. Reattach the same disk; do not
  wipe it during rollback.
- **Migrations:** `python -m migrations.runner down --steps <n>` only with a
  reviewed, backed-up database. Never roll back a migration whose data cannot be
  reconstructed.
- **Storage:** deleting a bucket is not part of rollback.
- **Vector index:** if Chroma is corrupted, delete the index and re-index
  verified guideline documents from canonical PostgreSQL rows.

A successful deployment is not proof of production readiness. The checklist in
`AGENTS.md` §11 and the unverified items above remain the release gate.
