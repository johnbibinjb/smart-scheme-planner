# API Reference

Base path: `/api/v1`. Interactive contracts: `/docs` (Swagger UI) and `/redoc`.
The generated OpenAPI document currently describes **29 paths / 34 operations**.

This page summarises behaviour that the schema alone does not show. The
generated OpenAPI document is authoritative for request and response fields.

## Authentication

Supabase Auth is the identity provider (ADR-0001). The backend performs the
password grant, verifies the issued access token against JWKS, then loads the
officer's roles and scopes from the database.

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email": "officer@example.gov.in", "password": "<password>"}
```

The response contains `access_token`, `token_type` and the officer profile with
role grants. Send it on every protected request:

```http
Authorization: Bearer <access_token>
```

- `GET /auth/me` returns the current profile and grants.
- `POST /auth/logout` ends the provider session; the frontend also clears its
  in-memory/session token.
- There is no self-registration and no local password store. A valid Supabase
  account without an active `public.users` row and role grant is rejected.
- The frontend stores the token in `sessionStorage`; there is no refresh-token
  rotation, so an expired token requires signing in again.

## Roles and capabilities

Backend authorization is authoritative. UI hiding is cosmetic.

| Capability | Used by |
|---|---|
| `projects:read` | Project list/detail, reference data, schemes |
| `projects:write` | Project create/update, engine runs, fact review |
| `projects:delete` | Project deletion |
| `documents:read` | Document metadata, content, pages |
| `documents:write` | Upload, delete, extraction |
| `planning:run` | Analyze, recommend, compare, convergence, roadmap |
| `compliance:run` | Assessment execution and officer review |
| `reports:read` | Stored assessment list/detail |
| `reports:generate` | Compliance report generation |
| `catalogue:read` | Scheme catalogue |
| `catalogue:write` | Guideline indexing |

Project and document visibility is also restricted by row-level security to the
officer's district/block/panchayat scope. Auditors have read-only access.

## Errors

Every handled error returns one envelope:

```json
{
  "error": {
    "code": "permission_denied",
    "message": "Your role cannot generate compliance reports",
    "request_id": "…",
    "details": null
  }
}
```

`X-Request-ID` is returned on every response and echoed in the envelope.
Common statuses: `400` invalid request, `401` missing/expired token, `403`
missing capability or scope, `404` not found in scope, `409` conflicting state,
`413` upload too large, `422` validation/business-rule failure, `429` rate limit
(login), `503` dependency unavailable.

API responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: strict-origin-when-cross-origin`, a restrictive
`Permissions-Policy`, and `Cache-Control: no-store`.

## Endpoint groups

### Health and index

| Method | Path | Notes |
|---|---|---|
| GET | `/health` (root, not under `/api/v1`) | Liveness; works without a database |
| GET | `/` | API index and documentation links |

### Auth

`POST /auth/login`, `POST /auth/logout`, `GET /auth/me`.

### Reference and catalogue

| Method | Path | Notes |
|---|---|---|
| GET | `/reference` | Departments, districts, blocks, panchayats |
| GET | `/schemes` | Current verified/effective versions; paginated and filterable |
| GET | `/schemes/categories` | Scheme categories |
| GET | `/schemes/{scheme_id}` | Criteria, funding, restrictions, documents, timeline |

Only verified, effective scheme versions are returned. Synthetic fixtures are
excluded in production.

### Projects

| Method | Path | Notes |
|---|---|---|
| GET | `/projects` | Scoped list; pagination, filters, safe sort |
| POST | `/projects` | Create a draft project with objectives/activities/budgets |
| GET | `/projects/{id}` | Project detail |
| PATCH | `/projects/{id}` | Partial update; status transitions are validated |
| DELETE | `/projects/{id}` | Allowed only where the stored state permits |

### Documents and facts

| Method | Path | Notes |
|---|---|---|
| POST | `/projects/{id}/documents` | Multipart upload of DPR or supporting document |
| GET | `/projects/{id}/documents` | Document list |
| GET | `/documents/{id}` | Metadata and a short-lived signed URL when supported |
| GET | `/documents/{id}/content` | Authenticated streaming download |
| GET | `/documents/{id}/pages` | Extracted page metadata |
| DELETE | `/documents/{id}` | Delete document and stored object where permitted |
| POST | `/documents/{id}/extract` | PyMuPDF extraction, OCR fallback, fact candidates |
| GET | `/projects/{id}/facts` | Extracted and reviewed facts |
| POST | `/facts/{id}/review` | Confirm, reject or correct a fact |

Uploads are validated by size, extension, declared MIME type, magic bytes and
PDF structure. DPRs must be PDFs. A correction creates a new `corrected` fact and
rejects the original, preserving the audit trail.

Extraction without Gemini uses a deterministic heuristic that returns candidate
facts with page references; a configured Gemini model may add candidates. The
model never confirms its own output — an officer reviews it.

### Planning (Engine A)

All endpoints require `planning:run` and a project in scope. Engine runs write
planning rows only through the database evaluator write context.

| Method | Path | Result |
|---|---|---|
| POST | `/planning/analyze` | Requirement profile, keywords, constraints, missing inputs, limitations |
| POST | `/planning/recommend` | Ranked candidates, exclusions, per-candidate citations, retrieval warnings |
| POST | `/planning/compare` | Side-by-side conditions for 2–10 scheme versions |
| POST | `/planning/convergence` | `permitted` / `restricted` / `prohibited` / `insufficient_evidence` with rule citation |
| POST | `/planning/roadmap` | Draft staged roadmap with dependencies and authorities |

A relevance score is **not** an eligibility approval. PENDING rules do not
exclude a scheme. A convergence outcome without a verified rule is
`insufficient_evidence`, never an assumed permission. Roadmaps are drafts and
never claim approval.

### Compliance and reports (Engine B)

| Method | Path | Result |
|---|---|---|
| POST | `/compliance/assess` | Run deterministic rules; stores `PASS`/`FAIL`/`PENDING`, evidence and missing items |
| GET | `/compliance/assessments` | Scoped assessment history |
| GET | `/compliance/assessments/{id}` | Stored results, citations, missing items, sufficiency |
| POST | `/compliance/assessments/{id}/reviews` | Officer review note; disagreement is recorded, not overwritten |
| GET | `/compliance/assessments/{id}/report` | Generate and return an immutable draft JSON snapshot with checksum |

Rules decide; AI explains. Missing evidence is `PENDING`, never a pass.
Reports are labelled draft and are not administrative approvals.

### Guidelines

| Method | Path | Notes |
|---|---|---|
| POST | `/guidelines/{id}/index` | Index a **verified** guideline into the persistent vector store; `replace_existing=true` replaces chunks |

Superseded or unverified documents are rejected. If embeddings or the vector
store are unavailable, the route returns a typed `503`; it never invents
citations.

## Pagination, filters and sorting

List endpoints return:

```json
{"items": [], "total": 0, "page": 1, "page_size": 20, "pages": 0}
```

`page` is 1-based; `page_size` is bounded. Unsupported sort fields are rejected
rather than silently ignored.

## Timeouts

The frontend API client uses a 15-second default and explicit longer budgets:

| Operation | Timeout |
|---|---|
| Planning analyze/recommend/compare/convergence/roadmap | 90 s |
| Compliance assessment and report | 90 s |
| Document upload / download | 120 s |
| Document extraction (PDF/OCR/Gemini) | 180 s |

Production Gemini configuration uses a per-attempt timeout and bounded retries
so the total stays below typical hosting request limits; see
[`../deployment/production-deployment.md`](../deployment/production-deployment.md).
