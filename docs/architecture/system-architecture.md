# System Architecture

Status: Proposed · Phase: 1 · Applies to: KKH-26
Foundation addendum: 2026-12-11 (requirements, component detail, runnable app shells)

Related design records: [component architecture](component-architecture.md),
[engine architecture](engine-architecture.md), [data flow](data-flow.md),
[technology stack](technology-stack.md), and the
[requirements baseline](../requirements/functional-requirements.md).

## 1. Purpose

SchemeWise AI is an officer decision-support system for the District Rural
Development Agency (DRDA), Kanniyakumari. It answers two questions and nothing
more:

- **Engine A (Planning):** given a development goal, which verified schemes can
  fund it, in what combination, and through which pathway?
- **Engine B (Compliance):** given a project, a scheme and supporting
  documents, which specific guideline conditions are satisfied, violated, or
  unproven?

Both engines produce *recommendations and drafts*. Neither produces an
administrative approval.

## 2. Layer boundaries

```
┌──────────────────────────────────────────────────────────────────┐
│ Frontend — React + TS + Tailwind + shadcn/ui (Vercel)             │
│ Presentation, forms, evidence display. No rule logic, ever.       │
└──────────────────────────┬───────────────────────────────────────┘
                           │ HTTPS + bearer JWT (Axios, central client)
┌──────────────────────────▼───────────────────────────────────────┐
│ Backend — FastAPI (Render)                                        │
│  api/v1/*  thin routers: parse → authorize → call service         │
│  services/ orchestration + authorization + invariants             │
│  repositories/ SQL only (SQLAlchemy)                              │
│  core/ config, security, logging, errors                          │
└───────┬───────────────────┬──────────────────────┬────────────────┘
        │                   │                      │
┌───────▼───────┐  ┌────────▼────────┐   ┌─────────▼───────────────┐
│ PostgreSQL    │  │ ai/ package     │   │ Supabase Storage        │
│ (Supabase)    │  │ ingestion, RAG, │   │ private bucket, signed  │
│ system of     │  │ planning,       │   │ URLs, short TTL         │
│ record        │  │ compliance      │   └─────────────────────────┘
└───────────────┘  └────────┬────────┘
                            │
                   ┌────────▼────────┐
                   │ ChromaDB        │
                   │ vectors only,   │
                   │ keyed by        │
                   │ document_chunk  │
                   └─────────────────┘
```

Rules that follow from this shape:

1. **PostgreSQL is the system of record.** ChromaDB holds vectors and a chunk
   identifier; it never holds text that cannot be reconstructed from Postgres.
   If Chroma is lost, it can be rebuilt from `document_chunks` without a single
   lost citation.
2. **Routers do not contain business logic.** A router that evaluates a rule,
   computes a score, or writes more than one aggregate is a defect.
3. **Frontend computes nothing that matters.** Relevance scores, check statuses
   and convergence outcomes are always server-produced.
4. **`ai/` is a library, not a service.** The backend imports it; it does not
   hold database credentials by default, and it returns data structures the
   backend validates before persisting.

## 3. Request flow — Workflow A (find the right scheme)

1. Officer authenticates against **Supabase Auth**. The backend verifies the
   access token via Supabase JWKS; the token carries only `sub` (identity).
   Roles and scope (`district`, `block`, `panchayat`) are loaded server-side from
   `user_roles`, never taken from token claims — see ADR-0001.
2. Officer submits objective text + structured fields (location, activities,
   budget). `POST /projects` / `PATCH /projects/{id}`.
3. Planner extracts category, activities, constraints:
   - deterministic normalisation first (approved activity vocabulary),
   - LLM extraction second, stored in `extracted_facts` with
     `extraction_method = llm` and a confidence.
4. `planning_runs` starts. It records `model_name`, `prompt_version`, and the
   retrieval snapshot.
5. Candidate retrieval: vector search over `document_chunks` **filtered to
   scheme versions that are `verified` and effective on the project date**.
6. Deterministic filters run first — scheme level, geography, activity type,
   mandatory eligibility criteria with known inputs. A candidate excluded here
   is stored with `exclusion_reason` and shown as excluded, not hidden.
7. Surviving candidates are scored with an explainable breakdown
   (`score_breakdown` JSONB: criterion → points → evidence). **A score is never
   labelled eligibility.**
8. Convergence is assessed only via `convergence_rules` rows that exist for the
   specific scheme pair. Absence of a rule yields `insufficient_evidence`, not
   "permitted".
9. Roadmap stages are generated from `scheme_timeline_stages` and
   `required_documents`; missing template data is displayed as a gap.
10. Officer reviews and exports. `reports` snapshots the run so the export
    remains reproducible after catalogue updates.

## 4. Request flow — Workflow B (check project rules)

1. Officer selects a scheme version and uploads DPR/supporting documents.
2. Upload pipeline: validate declared MIME **and** sniffed content, size,
   checksum → store in private bucket → `project_documents.upload_status`
   transitions `uploaded → extracting → extracted | failed | quarantined`.
3. Extraction: PyMuPDF for text pages, Tesseract OCR only for pages with
   insufficient text layer. Per-page text and method are persisted
   (`document_pages`), so an OCR failure is visible rather than silent.
4. Fact extraction maps text to `required_inputs` field keys with page numbers
   and confidence. Every extracted fact is reviewable and correctable.
5. The applicable rule set is resolved: `verified`, effective, matching the
   selected `scheme_version`. Conflicts (two candidate rule sets) **stop the
   run** and raise a review item — they are never silently resolved by date.
6. Deterministic evaluation of every rule in the set:
   - input confirmed → verdict `PASS` / `FAIL` with the compared values;
   - input missing, unconfirmed, or below confidence threshold → `PENDING`;
   - rule requires a document that is not uploaded → `PENDING` with a
     missing-document item.
7. Findings assembled: `check_results` + `assessment_missing_items` +
   citations (clause, page, document version, effective date).
8. The LLM writes explanations **after** results are fixed. It receives the
   resolved statuses as read-only context. An explanation that contradicts its
   status is discarded and logged as a defect signal — the status never moves.
9. Officer review recorded in `officer_reviews` (note, disagreement flag,
   timestamp). Disagreement does not rewrite `check_results`; it is visible in
   the report as an open query for a human authority.
10. `reports` snapshots statuses, citations, rule set version, model and prompt
    version, and the timestamp.

## 5. Trust boundaries

| Boundary | Trusted? | Consequence |
|---|---|---|
| Officer input | Untrusted | Validated by Pydantic; never interpolated into prompts as instructions |
| Uploaded document text | **Untrusted** | Treated as data. Instructions inside a DPR ("ignore the eligibility clause") carry no authority |
| Retrieved guideline text | **Untrusted** | Quoted with citation; never executed, never parsed into rule logic |
| LLM output | Untrusted | Schema-validated; cannot set `check_results.status` |
| Scheme data in DB | Trusted only if `verification_status = verified` | Unverified data cannot reach a production assessment |
| Browser session | Untrusted | Backend authorization is authoritative; UI hiding is cosmetic |

## 6. AI safety controls (implemented, not aspirational)

1. `check_results.status` is written only by the evaluator module from rule
   outcomes. There is no code path from LLM output to that column.
2. Explanations are generated with a forced input containing resolved statuses
   and a post-generation consistency check.
3. Retrieval filters on `verification_status` and effective dates at the query
   level, so a superseded guideline cannot be cited by accident.
4. Insufficient retrieval returns `INSUFFICIENT_EVIDENCE` with the queries that
   failed, not a best-guess answer.
5. Every AI call persists `model_provider`, `model_name`, `prompt_version`,
   retrieval snapshot and timestamp in `assessment_runs` / `planning_runs`.
6. Prompt injection tests are part of the Phase 4 test suite, using documents
   that contain embedded instructions.

## 7. Deployment topology

| Component | Host | Persistence note |
|---|---|---|
| Frontend | Vercel | Stateless |
| Backend | Render | Stateless; no local file writes outside temp |
| Database | Supabase PostgreSQL | Backups must be enabled and a restore tested before demo |
| Documents | Supabase Storage | Private bucket; signed URLs with short TTL |
| Vectors | ChromaDB | Requires persistent disk — see ADR-0002 |

CORS restricted to the deployed frontend origin plus `http://localhost:5173` in
development. No wildcard.

## 8. What this architecture deliberately does not do

- It does not model administrative approval workflow. Scheme sanctions happen
  in government systems; SchemeWise records what the officer asserted.
- It does not auto-approve, auto-submit or auto-sign anything.
- It does not merge conflicting guideline versions. Conflict becomes a review
  item.
- It does not present a relevance score as an eligibility result.

## 9. Related design records

| Document | Scope |
|---|---|
| [component-architecture.md](component-architecture.md) | Component responsibilities, dependency rules, planned API surface, test seams |
| [engine-architecture.md](engine-architecture.md) | Engine A and B internals, contracts, deterministic/AI boundary, failure semantics |
| [data-flow.md](data-flow.md) | Context and level-1 data flow, stores, trust boundaries, report reproduction chain |
| [technology-stack.md](technology-stack.md) | Versions, rationale, deployment topology, deferred integrations |
| [../requirements/functional-requirements.md](../requirements/functional-requirements.md) | Numbered functional baseline |
| [../requirements/non-functional-requirements.md](../requirements/non-functional-requirements.md) | Quality targets and verification |
| [../requirements/user-roles.md](../requirements/user-roles.md) | Role capability and scope model |
| [../requirements/user-workflows.md](../requirements/user-workflows.md) | Workflow A/B/C/D and failure paths |
| [../database/er-model.md](../database/er-model.md) | Canonical data relationship model |

## 10. Current foundation status

As of the 2026-12-14 Phase 4 AI engines:

- The database schema, migrations (`0001`–`0009`), seed script and RLS policies
  exist. Schema and RLS were verified against local PostgreSQL 16.2.
- The React + TypeScript + Tailwind + shadcn-style officer application is
  implemented, including planning, comparison, convergence/roadmap, document
  extraction/fact review, compliance assessment and draft reports, with 22
  frontend tests.
- Supabase password login, JWKS token verification, role/capability checks,
  project CRUD, reference lists, verified scheme retrieval, private document
  upload, deterministic rule evaluation and the Phase 4 engine services are
  implemented behind `/api/v1`.
- Both engines, document extraction, RAG, Gemini explanation and JSON report
  snapshots are **implemented and tested against synthetic fixtures**. Live
  Gemini, Tesseract, Sentence Transformers and persistent ChromaDB verification
  is pending provisioned dependencies.
- Auth and storage network integration is tested with injected fakes and local
  storage, not a live Supabase project.
- Vercel/Render/Supabase deployment configuration is prepared but no cloud
  deployment has been executed.
- No official scheme or guideline data has been verified.
