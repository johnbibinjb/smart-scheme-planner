# Testing Guide

All commands below were executed on 2026-12-14 against the reference machine.
Counts are the observed results, not targets.

## 1. Quick reference

| Suite | Command (working directory) | Observed result |
|---|---|---|
| Backend (DB + API + engines) | `backend/`: `.\.venv\Scripts\python.exe -m pytest -q` | **175 passed** |
| AI library | repository root: `.\backend\.venv\Scripts\python.exe -m pytest -q ai/tests` | **143 passed, 1 skipped** |
| Frontend | `frontend/`: `npm run test:run` | **22 passed / 9 files** |
| TypeScript | `frontend/`: `npm run typecheck` | passed |
| Lint | `backend/`: `.\.venv\Scripts\ruff.exe check app tests` | passed |
| Lint | repository root: `.\backend\.venv\Scripts\ruff.exe check ai` | passed |
| Frontend lint | `frontend/`: `npm run lint` | exits 0 with warnings |
| Production build | `frontend/`: `$env:VITE_API_BASE_URL='http://localhost:8000/api/v1'; npm run build` | passed |
| OpenAPI | `backend/`: `python -c ...` (below) | 29 paths / 34 operations |

The skipped AI test requires the optional Sentence Transformers package/model.
It is reported as skipped, never as a pass.

## 2. Backend suite

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

The suite starts its own PostgreSQL cluster in a separate data directory and
creates a **non-superuser** login role that is a member of `sw_app` without
`BYPASSRLS`. RLS assertions therefore run under the same policy enforcement as
the application. The test database is dropped and recreated per session.

To use an existing database, set `TEST_DATABASE_URL`. It is assumed disposable,
must be empty, and receives migrations; the fixture does not drop an externally
supplied database.

### Coverage map

| File | What it proves |
|---|---|
| `test_00_connection.py` | Engine connection and healthcheck shape |
| `test_01_migrations.py` | Ordered apply, checksums, full down/up cycle including `0008`–`0009` |
| `test_02_constraints.py` | Foreign keys, uniqueness, CHECK constraints, status invariants |
| `test_03_rls.py` | Scoped reads/writes as different officers and auditor, evaluator-only writes |
| `test_10_models_and_rules.py` | ORM relationships and deterministic rule evaluator (`PASS`/`FAIL`/`PENDING`, malformed rules) |
| `test_11_api_auth.py` | Login, token signature/issuer/audience/expiry, revoked and unprovisioned users, logout |
| `test_12_api_projects.py` | Project CRUD, scope isolation, status transitions, audit |
| `test_13_api_schemes.py` | Verified/effective catalogue, superseded exclusion, detail contracts |
| `test_14_api_documents.py` | Upload validation, size/MIME/magic bytes, private download, deletion rules |
| `test_15_api_engines.py` | Planning recommendation/compare/convergence/roadmap; compliance assess/review/report with synthetic fixtures |
| `test_16_api_intelligence.py` | PDF extraction, fact review/correction, guideline indexing, re-index/replace, capability denial |
| `test_16_api_reference_lists.py` | Reference data and stored assessment list labels |
| `test_17_phase5_e2e.py` | Complete Workflow A and Workflow B through the public API, including RLS writes and report checksum |
| `test_api_health.py` | Liveness, CORS, security headers on normal and preflight responses, error envelopes |

### Phase 5 integration tests

`test_17_phase5_e2e.py` logs in as a district officer, creates a project, indexes
a verified synthetic guideline, runs analyze → recommend (asserting citations) →
compare → convergence → roadmap, then in Workflow B uploads a DPR and estimate,
extracts facts, confirms a fact, runs a deterministic assessment, corrects the
project's fiscal year, reruns to `PASS`, records officer review, generates a
report, verifies its checksum, and confirms an auditor cannot generate it.

The fixture removes only rows created during the module (`SW/E2E/%` projects and
dependent planning/assessment/report rows). Seeded fixtures are untouched.

### OpenAPI check

```powershell
cd backend
.\.venv\Scripts\python.exe -c "from app.main import create_app; s=create_app().openapi(); print(len(s['paths']), sum(len(v) for v in s['paths'].values()))"
```

Expected: `29 34`.

## 3. AI library suite

```powershell
# repository root, using the backend virtualenv
.\backend\.venv\Scripts\python.exe -m pytest -q ai/tests
.\backend\.venv\Scripts\ruff.exe check ai
```

| Area | Files |
|---|---|
| PDF extraction and OCR fallback | `test_pdf.py` |
| Chunking and citation metadata | `test_chunking.py` |
| Embeddings (hash + optional model) | `test_embeddings.py` |
| Chroma/in-memory vector stores and persistence reopen | `test_store.py` |
| Retrieval filters and citations | `test_retrieval.py` |
| Planning scores, exclusions, comparison, convergence, roadmap | `test_scoring.py`, `test_convergence.py`, `test_roadmap.py` |
| Deterministic fact/financial/document checks | `test_facts.py`, `test_financial.py`, `test_documents.py` |
| Gemini adapter retry/timeout/JSON/injection handling | `test_gemini.py` |
| Prompt safety and versioning | `test_prompts.py` |

`test_store.py::test_chroma_persists_chunks_across_adapter_reopen` verifies that
a Chroma directory survives reopening the adapter in-process. Hosted restart
persistence still requires a provisioned persistent disk.

## 4. Frontend suite

```powershell
cd frontend
npm run test:run
npm run typecheck
npm run lint
```

The frontend tests mock the API boundary. They cover unauthenticated redirects,
login, role denial, project form validation, scheme discovery/filtering,
recommendation rendering, convergence/roadmap, compliance display, assessment
review/report, document upload type rejection, and fact review. They do **not**
prove browser-to-backend integration.

### Production build guard

The build must fail when the API URL is missing, and pass when it is set:

```powershell
cd frontend
npm run build       # expected: fails with VITE_API_BASE_URL is required …
$env:VITE_API_BASE_URL='http://localhost:8000/api/v1'
npm run build       # expected: succeeds
```

The current bundle is one JavaScript chunk of about 675 kB (191 kB gzip). This
is a Vite warning, not a failure; route-level code splitting remains an
improvement.

## 5. Security checks exercised by tests

- RLS for district/block/panchayat scopes and auditor read-only visibility.
- Evaluator-only inserts for planning and assessment output; request context is
  rejected by the database.
- Upload size, extension, declared MIME, magic bytes and PDF structure.
- Token signature, issuer, audience, expiry, inactive/unprovisioned users.
- Capability denial for report generation and catalogue writes.
- Officer fact correction preserved as a new row; original rejected.
- Report checksum recomputed from the stored snapshot.
- Security headers on normal and CORS preflight responses.
- Error envelope does not expose stack traces.

## 6. Not covered

| Gap | Consequence |
|---|---|
| No live Supabase project | Login, JWKS network fetch, Storage bucket and CORS are unverified in a deployed environment |
| No live Gemini key | Provider latency, quota errors, safety blocks and live extraction are unverified |
| No Tesseract binary | Scanned-page OCR and Tamil OCR quality are unverified |
| No Sentence Transformers model | Semantic retrieval quality and dimension mismatch are unverified |
| No persistent Chroma volume | Hosted restart persistence is unverified |
| No browser E2E suite | Full UI-to-API flow is verified only at the API layer |
| No load/performance test | Concurrency, memory and long-PDF latency are unmeasured |
| No official corpus | All recommendations/rules use labelled synthetic fixtures |

These are tracked in [`../troubleshooting.md`](../troubleshooting.md) and the
Phase 5 handover report; they are not silently treated as passes.

## 7. CI

[`../../.github/workflows/ci.yml`](../../.github/workflows/ci.yml) mirrors these
commands for backend, AI and frontend. It has not been executed in GitHub
Actions from the development machine; the first run must be recorded before it
is treated as a required check.
