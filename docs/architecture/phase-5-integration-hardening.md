# Phase 5 — Integration, Hardening and Handover

Date: 2026-12-14. Scope: connect the Phase 1–4 pieces, verify Workflows A and B
through the public API, fix confirmed integration defects, prepare deployment
and demonstration material. No new product features or post-Phase-5 work.

## 1. Contract audit

- Compared every frontend service call with the generated OpenAPI document.
  All **29 paths / 34 operations** have matching client modules; no duplicate
  route or service modules were found.
- Planning, compliance, document and report contracts are shared through typed
  Pydantic schemas and matching TypeScript types.
- Engine writes use `evaluator_write_context`; ordinary reads/writes use the
  authenticated request context and RLS.
- The Phase 2 `backend/app/services/engines.py` placeholder was already removed;
  the implemented engines are the only planning/compliance services.

## 2. Defects found and fixed

| Defect | Impact | Fix |
|---|---|---|
| Global frontend 15 s timeout applied to long AI/rule calls | Planning, assessment, report and extraction could abort while the server was still working | Per-operation 90 s / 120 s / 180 s timeouts |
| Production build silently defaulted to `http://localhost:8000/api/v1` | A deployed bundle could call the viewer's localhost | Build fails without `VITE_API_BASE_URL`; runtime guard remains as a second check |
| No baseline API security headers | MIME sniffing/framing/caching hardening missing | `SecurityHeadersMiddleware` on normal and preflight responses |
| Async upload route called synchronous storage/DB work | Blocked the event loop under concurrent uploads | `run_in_threadpool` for the upload service call |
| `recommendation_citations` inserted after the evaluator context ended | RLS rejected the insert; planning recommendation failed whenever RAG returned citations | Flush inside `evaluator_write_context` |
| Vector index could outlive deleted guideline clauses | FK violation or citation to a non-existent clause | Resolve cited clause IDs against `guideline_clauses`, exclude stale citations, warn and re-index guidance |
| Gemini client/property initialization not closed or locked | Connection/resource leak; possible duplicate client construction | Locked lazy construction and shutdown close |
| Render blueprint lacked AI settings/disk/OCR handling | Restarts lose chunks; AI configuration incomplete | Added persistent disk, Chroma/HF paths, Gemini bounds, OCR-disabled native runtime and optional Dockerfile |

## 3. Security review

Implemented and tested:

- Supabase password grant proxied by the backend; tokens verified for signature,
  issuer, audience and expiry; roles/scopes loaded per request.
- Capability checks on every protected service operation; backend remains
  authoritative when the UI hides controls.
- RLS for district/block/panchayat scopes and auditor read-only access; tests run
  as a non-superuser role.
- Evaluator-only inserts for planning/assessment output; the database rejects
  request-context writes to those tables.
- Upload validation by size, extension, declared MIME, magic bytes and PDF
  structure; bounded reads; private storage; authenticated streaming download.
- Exact CORS allow-list; wildcard rejected by configuration validation.
- Security headers, generic error envelopes with request IDs, no stack traces or
  secrets in responses.
- Secrets only in environment variables; `.env` ignored; examples contain
  placeholders.
- Retrieved guideline text is treated as untrusted data; prompt-injection
  detection and prompt versioning are tested.
- The LLM cannot write `check_results`; deterministic rules decide outcomes.

Not verified: live Supabase JWKS/Storage, a live Gemini key, hosted CORS, and
secret-manager configuration in Render/Vercel.

## 4. Performance and reliability review

| Area | Current behaviour | Evidence / limit |
|---|---|---|
| Upload memory | Content-Length checked, then at most `limit + 1` bytes read | Code review; upload tests |
| Large PDFs | `AI_MAX_PDF_PAGES=300`, per-page character cap, OCR only on thin text layers | Unit/API tests; no large-file benchmark |
| OCR | 90 s per page timeout; OCR failure degrades to embedded text with a warning | Stubbed tests; live Tesseract unavailable |
| Gemini | Per-attempt timeout 30 s, bounded retries; production blueprint uses 1 retry | Adapter tests; no live latency/quota test |
| Embeddings | Pinned model, batch size 32, lazy load | Optional-model test skipped locally |
| Chroma | Persistent adapter; rebuildable from PostgreSQL chunks | Adapter reopen test passes; hosted restart untested |
| Database | Indexed foreign keys/query paths; bounded page sizes; RLS-aware queries | Schema/tests; no query-plan benchmark |
| Background work | Extraction/assessment/report are synchronous; `processing_jobs` exists but no worker | Large jobs may exceed request budgets; documented limitation |
| Error recovery | Typed AI limitations, per-page OCR warnings, retrieval warnings, deterministic fallbacks, Gemini retries | Unit/API tests |
| Frontend bundle | One chunk ~675 kB (191 kB gzip) | Build output; code splitting is future work |

No load, soak or memory-profiling test was executed. Performance claims are
limited to the bounded behaviour above.

## 5. Verification added

- `backend/tests/test_17_phase5_e2e.py` — Workflow A and B through the API,
  including RAG citation persistence and RLS; module-scoped cleanup.
- `backend/tests/test_api_health.py` — security headers on normal and preflight
  responses.
- `ai/tests/test_store.py` — Chroma adapter persistence across reopen.
- `frontend` build guard verified manually (failure without the URL, success
  with it); existing Vitest suite remains green.
- GitHub Actions workflow mirrors the local commands; not yet executed on GitHub.

## 6. Residual risks

1. No cloud environment or live providers; deployment is configuration-only.
2. No official scheme/guideline corpus or verified rules; all engine data is
   synthetic.
3. No browser E2E or load test.
4. No background worker for very large extraction/assessment jobs.
5. ADR-0002's hosted disk decision is implemented in the blueprint but not
   provisioned/restart-tested.
6. `SECRET_KEY` is reserved and unused by the current application code.

These risks are carried into the final handover and must not be presented as
resolved.
