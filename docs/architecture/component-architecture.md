# Component Architecture

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Companion: [`system-architecture.md`](system-architecture.md)

## 1. Purpose

This document decomposes the system into components, states each component's
responsibility, and fixes the dependency rules that keep the frontend, API,
business logic, AI layer, and data layer separable. Diagrams show the planned
architecture; only the application shells and database foundation exist today.

## 2. Layered view

```mermaid
flowchart TB
    subgraph P["Presentation — React + TypeScript"]
        P1["Officer shell"]
        P2["Project workspace"]
        P3["Planning workspace"]
        P4["Compliance workspace"]
        P5["Catalogue admin"]
        P6["Reports and audit"]
        P7["Central API client"]
    end

    subgraph A["API — FastAPI /api/v1"]
        A1["Auth dependency"]
        A2["Project routes"]
        A3["Scheme and guideline routes"]
        A4["Document routes"]
        A5["Planning routes"]
        A6["Compliance routes"]
        A7["Report and admin routes"]
    end

    subgraph B["Business logic — services and engines"]
        B1["Identity and authorization"]
        B2["Project service"]
        B3["Catalogue service"]
        B4["Document service"]
        B5["Engine A: Scheme Planning"]
        B6["Engine B: Eligibility and Compliance"]
        B7["Report service"]
        B8["Audit service"]
    end

    subgraph I["AI intelligence — importable library"]
        I1["Ingestion and chunking"]
        I2["Embeddings and retrieval"]
        I3["Extraction (Gemini)"]
        I4["Explanation generation"]
        I5["Prompts and schemas"]
    end

    subgraph D["Data — Supabase and ChromaDB"]
        D1["PostgreSQL: system of record"]
        D2["Storage: private documents"]
        D3["ChromaDB: vectors + chunk ids"]
    end

    P1 --> P2
    P2 --> P7
    P3 --> P7
    P4 --> P7
    P5 --> P7
    P6 --> P7
    P7 -->|"HTTPS JSON + bearer JWT"| A1
    A1 --> A2
    A1 --> A3
    A1 --> A4
    A1 --> A5
    A1 --> A6
    A1 --> A7
    A2 --> B1
    A2 --> B2
    A3 --> B3
    A4 --> B4
    A5 --> B5
    A6 --> B6
    A7 --> B7
    B2 --> B8
    B3 --> B8
    B4 --> I1
    B5 --> I2
    B5 --> I3
    B5 --> I4
    B6 --> I2
    B6 --> I3
    B6 --> I4
    B2 --> D1
    B3 --> D1
    B4 --> D1
    B4 --> D2
    B6 --> D1
    B7 --> D1
    I1 --> D2
    I2 --> D3
    I4 --> I5
```

## 3. Presentation layer

### 3.1 Current foundation

| Component | Location | State |
|---|---|---|
| Application entry | `frontend/src/main.tsx` | Implemented |
| Router shell | `frontend/src/routes/` | Implemented (single overview route) |
| Layout shell | `frontend/src/layouts/AppShell.tsx` | Implemented |
| Overview page | `frontend/src/pages/OverviewPage.tsx` | Implemented |
| API client | `frontend/src/services/api/client.ts` | Implemented |
| Health check hook | `frontend/src/hooks/useApiHealth.ts` | Implemented |
| shadcn-style primitives | `frontend/src/components/ui/` | Implemented foundation |
| Feature modules | `frontend/src/features/` | Reserved, empty |

### 3.2 Planned module boundaries

| Module | Responsibility | Must not do |
|---|---|---|
| `features/auth` | Session bootstrap, token refresh, protected route | Decide authorization |
| `features/projects` | Project forms, lists, scope-aware detail | Compute eligibility |
| `features/planning` | Run setup, candidate display, comparison, convergence, roadmap | Rank or score locally |
| `features/compliance` | Upload, fact review, check results, missing items, review | Evaluate rules locally |
| `features/catalogue` | Admin CRUD, verification queue, source metadata | Publish without reviewer action |
| `features/reports` | Report list, snapshot view, export | Edit issued snapshots |
| `features/admin` | Users, roles, scopes | Read secrets or audit internals beyond API |

Rules:

1. Components render server-provided statuses; they never derive `PASS`/`FAIL`.
2. All network access goes through `services/api`; no component calls Axios
   directly.
3. Authorization hiding is cosmetic; every action is re-checked server-side.
4. No mock data in production views; empty states are explicit.

## 4. API layer

| Component | Responsibility |
|---|---|
| `app/main.py` | App factory, CORS, exception handlers, router registration |
| `app/api/v1/router.py` | Versioned router composition |
| `app/api/v1/routes/health.py` | Liveness endpoint (implemented) |
| `app/api/v1/routes/auth.py` | Login, profile, logout (implemented) |
| `app/api/v1/routes/projects.py` | Project CRUD and status (implemented) |
| `app/api/v1/routes/schemes.py` | Catalogue search, detail, categories (implemented) |
| `app/api/v1/routes/guidelines.py` | Source, document, clause retrieval and verified-guideline indexing (implemented) |
| `app/api/v1/routes/documents.py` | Upload, metadata, content, delete, extraction, pages and fact review (implemented) |
| `app/api/v1/routes/planning.py` | Analyze, recommendation, comparison, convergence, roadmap (implemented) |
| `app/api/v1/routes/compliance.py` | Assessment history/read, deterministic assessment, reviews and draft report (implemented) |
| `app/api/v1/routes/reports.py` | Report generation and export (JSON snapshot via compliance route; PDF/DOCX export planned) |
| `app/api/v1/routes/admin.py` | Users, roles, verification queue (planned) |
| `app/core/dependencies.py` | Auth context, DB session, capabilities, request ID dependencies (implemented) |

Route rules:

- Parse and validate input with Pydantic.
- Authorize before any repository call.
- Call one service method; no SQL, scoring, or rule evaluation in the route.
- Return a typed response schema; never return ORM objects directly.
- Use consistent error envelopes with a request ID.

## 5. Business logic layer

| Service | Responsibility | Depends on |
|---|---|---|
| `IdentityService` | Resolve principal, roles, scopes, active status | Supabase JWKS, user repository |
| `ProjectService` | Validate and persist project aggregate; status transitions | Project repository |
| `CatalogueService` | Search verified catalogue; version resolution | Catalogue repository |
| `DocumentService` | Validate/storage metadata, extraction orchestration, fact review | Storage, extraction adapter |
| `PlanningService` | Orchestrate Engine A; persist run, recommendations, citations | Engine A package, catalogue |
| `ComplianceService` | Orchestrate Engine B; persist run, checks, missing items | Engine B package, catalogue |
| `ReportService` | Snapshot a completed run; enforce immutability | Run repositories |
| `AuditService` | Append audit events with actor/request context | Audit repository |

Business rules live here or in pure engine modules, never in route handlers.

## 6. AI intelligence layer

The `ai/` package is a **library imported by the backend**, not an independently
deployed service. It has no database credentials by default.

| Package | Responsibility | State |
|---|---|---|
| `ai/ingestion` | PDF/Tamil text preparation, clause-aware chunking | Placeholder |
| `ai/embeddings` | Sentence-transformer embedding adapter | Placeholder |
| `ai/retrieval` | ChromaDB query, metadata filtering, citation assembly | Placeholder |
| `ai/scheme_planning` | Requirement analysis, scoring support, explanation | Placeholder |
| `ai/compliance` | Fact extraction, explanation, consistency guard | Placeholder |
| `ai/prompts` | Versioned prompt templates and output schemas | Placeholder |
| `ai/tests` | Retrieval, extraction, injection, and consistency tests | Placeholder |

Hard boundary: no AI component writes `check_results.status`. The evaluator is
the only writer. AI outputs are schema-validated and stored as explanations or
candidate facts.

## 7. Data layer

| Store | Data | Access |
|---|---|---|
| Supabase PostgreSQL | Users, roles, schemes, guidelines, rules, projects, documents metadata, facts, runs, results, reports, audit | SQLAlchemy repositories as `sw_app`; RLS enforced |
| Supabase Storage | DPR/supporting documents | Private bucket; short-lived signed URLs |
| ChromaDB | Embeddings and chunk IDs | AI retrieval through an adapter; rebuilt from PostgreSQL |
| Local filesystem | Development-only Chroma persistence and temp extraction | Never production state |

PostgreSQL is the system of record. If ChromaDB is lost, vectors can be rebuilt
from `document_chunks`; citations remain intact.

## 8. Cross-cutting components

| Concern | Component | Rule |
|---|---|---|
| Configuration | `app/core/config.py`, `.env.example` | Secrets from environment; fail closed |
| Request context | `middleware/request_id.py` (planned) | Propagate request ID to logs and audit |
| Errors | `app/core/errors.py` (planned) | Stable error codes; no internal detail leaked |
| Logging | `app/core/logging.py` (planned) | Structured JSON; redact secrets and document text |
| Authorization | Service layer + RLS | Backend authoritative; RLS defence in depth |
| Audit | `AuditService` | Append-only; actor, action, resource, request ID |
| Tracing | OpenTelemetry-compatible hooks (planned) | No sensitive payloads |

## 9. Dependency rules

```text
frontend  ->  HTTP API only
api       ->  schemas, services, dependencies
services  ->  repositories, ai (through interfaces), core
repositories -> database session, models
ai        ->  core interfaces, external AI SDKs (no FastAPI, no DB credentials)
models    ->  SQLAlchemy only
schemas   ->  Pydantic only
core      ->  no feature imports
```

Forbidden:

- `frontend` importing backend code or SQL.
- `api` calling an ORM session directly for business operations.
- `services` importing FastAPI request objects.
- `ai` importing `app.api` or writing compliance statuses.
- `models` importing services or routes.
- Duplicate rule logic in frontend, prompts, and evaluator.

## 10. Interface contracts

| Contract | Producer | Consumer | Notes |
|---|---|---|---|
| Health response | API | Frontend/monitoring | `status`, `service`, `version`, `environment` |
| Project DTO | Project service | API/frontend | Validated, scope-filtered |
| Candidate recommendation DTO | Engine A | Planning service/UI | Includes exclusions, score breakdown, citations |
| Rule outcome DTO | Evaluator | Compliance service/UI | `PASS`/`FAIL`/`PENDING` + reason + inputs |
| Missing item DTO | Engine B | Compliance service/UI | Type, blocking flag, corrective action |
| Citation DTO | Retrieval/catalogue | Reports/UI | Document version, clause, page range, source |
| AI explanation DTO | AI layer | Service | Schema-validated; cannot contain a status change |

All DTOs are versioned with the API. The OpenAPI document is the contract of
record for the HTTP boundary.

## 11. Deployment units

| Unit | Runtime | Scaling |
|---|---|---|
| `frontend` | Vercel static build | CDN |
| `backend` | Render web service | Stateless horizontal scale |
| `ai` | Imported into backend; optional worker later | Separate worker only if job load requires it |
| PostgreSQL | Supabase | Managed |
| Object storage | Supabase Storage | Managed |
| ChromaDB | Persistent disk or managed vector service (ADR-0002) | Single writer; rebuildable |

## 12. What this architecture does not claim

- There is no implemented authentication, project API, planning engine,
  compliance engine, RAG pipeline, or report generator yet.
- The `ai/` packages are placeholders; no Gemini, LangChain, sentence-transformer,
  PyMuPDF, Tesseract, or Chroma integration exists.
- The schema and RLS foundation are implemented and tested; the application
  layers above it are not.
- Deployment hosting is planned, not provisioned.

## 13. Test seams

| Seam | Test type |
|---|---|
| API routes | FastAPI TestClient integration tests |
| Services | Unit tests with fake repositories |
| Rule evaluator | Pure deterministic fixtures; no DB/network |
| Retrieval | Fixed corpus with citation assertions |
| Document extraction | Known PDF text/OCR fixtures |
| Frontend | Component tests, mocked API client, route tests |
| RLS | Real PostgreSQL as a non-superuser role |
| End-to-end | Controlled fixtures for Workflows A and B |
