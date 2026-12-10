# AGENTS.md --- KKH-26 SchemeWise AI

**Project:** SchemeWise AI\
**Purpose:** Government Scheme Planning and Decision Support System\
**Version:** 1.0\
**Date:** 10 December 2026

This file defines the mandatory working instructions for AI coding
agents and human developers working in this repository. Read it before
creating, editing, or deleting files.

------------------------------------------------------------------------

## 1. Product objective

Build a secure, traceable application that helps authorized government
officers:

1.  Find suitable Central Government and Tamil Nadu Government schemes
    for a development project.
2.  Compare relevant schemes and assess whether scheme convergence is
    permitted.
3.  Prepare a project implementation roadmap.
4.  Check a project proposal or DPR against the applicable official
    scheme guidelines.
5.  Identify eligibility gaps, financial issues, missing documents,
    missing approvals, and corrective actions.
6.  Generate reports that show the evidence and guideline references
    behind each result.

This is an **application and decision-support system**, not a static
marketing website.

### The two core engines

**Engine A --- Scheme Planning Engine** - Understand project
requirements. - Discover relevant schemes from the verified scheme
catalogue. - Rank and explain candidate schemes using evidence. -
Compare scheme conditions, funding, permitted activities, and
restrictions. - Assess possible convergence only after checking the
applicable rules. - Produce a proposed implementation roadmap.

**Engine B --- Scheme Eligibility & Compliance Engine** - Accept project
details and DPR/supporting documents. - Extract relevant facts from
documents. - Check scheme-specific eligibility and compliance rules. -
Classify each check as `PASS`, `FAIL`, or `PENDING`. - Identify missing
evidence, documents, approvals, and corrective actions. - Cite the exact
guideline version, clause, page, or source record used.

The engines may share services and data, but their responsibilities and
outputs must remain clearly separated.

------------------------------------------------------------------------

## 2. Non-negotiable engineering principles

1.  **Never fabricate government information.** Do not invent scheme
    names, eligibility conditions, funding amounts, deadlines,
    government orders, clauses, or official URLs.
2.  **Use verified sources.** Every production scheme and rule must have
    source metadata, verification status, effective dates, and version
    information.
3.  **Rules decide; AI explains.** Eligibility and compliance outcomes
    must be produced by deterministic, testable rule evaluation. The LLM
    may extract information, retrieve evidence, summarize, and explain;
    it must not silently override rule results.
4.  **Show uncertainty.** If a required fact or official rule is
    unavailable, return `PENDING` or `INSUFFICIENT_EVIDENCE`, not an
    assumed pass.
5.  **No unsupported convergence claims.** Never recommend combining
    schemes unless the relevant guidelines explicitly permit the
    proposed funding/activity arrangement. Flag possible overlap and
    double-funding restrictions.
6.  **Human decision authority.** The application supports officers; it
    does not make final administrative, financial, or statutory
    approvals.
7.  **Traceability.** Every recommendation and compliance result must be
    traceable to the project data, rule ID, scheme ID, guideline
    version, and evidence used.
8.  **Security by default.** Protect personal data, documents,
    credentials, and administrative operations.
9.  **Incremental development.** Implement one phase and verify its
    acceptance criteria before starting the next.
10. **No fake production workflows.** Mock data is allowed only when
    clearly labelled and isolated from production data.

------------------------------------------------------------------------

## 3. Technology baseline

Use the following stack unless a documented technical decision approves
a change.

  Layer               Technology
  ------------------- -----------------------------------------------------
  Frontend            React + TypeScript
  UI                  Tailwind CSS + shadcn/ui
  Routing             React Router
  API client          Axios
  Backend             Python + FastAPI
  Validation          Pydantic
  ORM                 SQLAlchemy
  Database            Supabase PostgreSQL
  File storage        Supabase Storage
  Authentication      Secure authentication with role-based authorization
  LLM                 Gemini API
  RAG orchestration   LangChain
  Embeddings          Hugging Face Sentence Transformers
  Vector store        ChromaDB with persistent production storage
  PDF extraction      PyMuPDF
  OCR                 Tesseract
  Frontend hosting    Vercel
  Backend hosting     Render
  Source control      GitHub

Do not assume that a service is production-ready merely because it works
locally. Confirm persistence, backups, secrets, quotas, and deployment
constraints.

------------------------------------------------------------------------

## 4. Repository organization

Use a monorepo:

``` text
scheme-wise-ai/
├── AGENTS.md
├── README.md
├── .gitignore
├── docs/
│   ├── architecture/
│   ├── database/
│   ├── api/
│   ├── business-rules/
│   └── deployment/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── utils/
│   ├── public/
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── middleware/
│   │   └── utils/
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   ├── .env.example
│   └── main.py
├── ai/
│   ├── ingestion/
│   ├── retrieval/
│   ├── embeddings/
│   ├── scheme_planning/
│   ├── compliance/
│   ├── prompts/
│   └── tests/
└── scripts/
```

Adjust the structure only when there is a clear reason. Keep frontend,
backend, and AI responsibilities separated.

------------------------------------------------------------------------

## 5. Development phases and required outputs

### Phase 1 --- Database and project foundation

**Goal:** Establish a correct, secure, versioned data model before
building application features.

Required domains: - Users, officer profiles, departments, roles, and
permissions. - Central and Tamil Nadu scheme catalogue. - Scheme
categories, eligibility criteria, permitted activities, restrictions,
funding conditions, required documents, and authorities. - Guideline
documents, source records, versions, effective dates, and verification
status. - Projects, locations, objectives, budgets, activities, and
status. - Uploaded documents, extracted facts, and verification state. -
Compliance rules, rule versions, assessment runs, and individual check
results. - Scheme recommendations, comparisons, convergence assessments,
and roadmaps. - Audit logs and report metadata.

Requirements: - Use UUID primary keys where appropriate. - Define
foreign keys, uniqueness constraints, indexes, and timestamps. -
Normalize core relational data; avoid storing all structured data in one
JSON field. - Use JSONB only for genuinely flexible or source-specific
attributes. - Define and test Row Level Security policies. - Keep
credentials and secrets out of migrations and source code. - Create
reversible, ordered migrations. - Seed only clearly labelled synthetic
development data unless official data has been verified.

**Deliverables:** ER diagram, schema documentation, migrations, seed
scripts, RLS policies, database connection test, and database tests.

**Acceptance gate:** Migrations apply cleanly; relationships and
constraints work; access policies are tested; no secrets are committed.

### Phase 2 --- Backend and API foundation

**Goal:** Build modular, documented, tested FastAPI services.

Required modules: - Authentication and authorization. - User and role
management. - Project CRUD and project status. - Scheme catalogue search
and retrieval. - Guideline and source retrieval. - Document upload and
metadata. - PDF text extraction and OCR processing. - Scheme planning
service interfaces. - Eligibility and compliance rule evaluation service
interfaces. - Reporting and audit services.

Requirements: - Use Pydantic request/response schemas. - Keep route
handlers thin; place business logic in services. - Use repositories for
database access where appropriate. - Validate inputs and file types,
sizes, and content. - Enforce authorization on every protected
endpoint. - Return consistent error responses. - Add pagination,
filtering, and safe sorting for list endpoints. - Add structured logging
without logging secrets or unnecessary sensitive document content. -
Provide OpenAPI/Swagger documentation. - Add unit and integration tests.

Suggested API groups: - `/api/v1/auth` - `/api/v1/users` -
`/api/v1/projects` - `/api/v1/schemes` - `/api/v1/guidelines` -
`/api/v1/documents` - `/api/v1/planning` - `/api/v1/compliance` -
`/api/v1/reports`

**Acceptance gate:** Backend starts reliably; database-backed CRUD
works; authentication and role checks pass; API tests pass; Swagger
accurately describes implemented endpoints.

### Phase 3 --- Frontend application

**Goal:** Build a usable officer-facing application connected to real
backend APIs.

Required screens: - Login and account access. - Officer dashboard. -
Project list, creation, editing, and project details. - Scheme discovery
and recommendation results. - Scheme comparison. - Convergence
assessment. - Implementation roadmap. - DPR and supporting-document
upload. - Extracted project information review. - Eligibility and
compliance assessment. - Passed, failed, and pending checks. - Missing
documents and approvals. - Evidence and guideline references. -
Reports. - Administrative scheme and guideline management, restricted to
authorized roles.

UX requirements: - Professional, accessible, responsive dashboard
layout. - Clear navigation and page hierarchy. - Consistent loading,
empty, success, and error states. - Clear distinction between `PASS`,
`FAIL`, and `PENDING`. - Ask users to confirm extracted facts before
using them in a compliance assessment when confidence is low. - Show
source references alongside recommendations and rule results. - Do not
use placeholder data in production views. - Do not display controls that
are not implemented.

Integration requirements: - Use a centralized API client. - Handle
authentication expiry safely. - Protect private routes. - Enforce
role-based UI visibility, while remembering that backend authorization
is authoritative. - Add form validation and accessible error messages.

**Acceptance gate:** Core pages render; login and route protection work;
project workflows use backend APIs; errors and loading states are
handled; frontend tests pass.

### Phase 4 --- AI engines and end-to-end integration

**Goal:** Implement the two engines using verified data and traceable
logic.

#### Engine A: Scheme Planning Engine

1.  Accept structured project information and optional natural-language
    descriptions.
2.  Extract project category, objectives, location, activities, budget,
    and relevant constraints.
3.  Search the verified scheme catalogue.
4.  Retrieve relevant guideline passages through RAG.
5.  Apply deterministic filters for mandatory eligibility and
    restrictions.
6.  Rank remaining candidate schemes using explainable relevance
    criteria.
7.  Explain each recommendation with supporting source references.
8.  Compare schemes by eligibility, funding conditions, activities,
    restrictions, and required documents.
9.  Assess proposed convergence against explicit guideline rules.
10. Produce a draft implementation roadmap with dependencies and
    approvals.

A relevance score must never be presented as official eligibility
approval.

#### Engine B: Scheme Eligibility & Compliance Engine

1.  Accept a project and selected scheme.
2.  Accept DPR and supporting documents.
3.  Extract text using PyMuPDF; use OCR for scanned pages when required.
4.  Extract facts with source-page references and confidence indicators.
5.  Allow users to review and correct extracted facts.
6.  Load the applicable, effective guideline version and rule set.
7.  Evaluate each rule deterministically.
8.  Record `PASS`, `FAIL`, or `PENDING` with reasons.
9.  Identify missing documents, evidence, approvals, and financial
    information.
10. Provide corrective actions and exact guideline references.
11. Generate a reviewable compliance report.

#### Rule engine requirements

Each rule should have, where applicable: - Stable rule ID. - Scheme
ID. - Guideline version ID. - Rule category. - Human-readable
description. - Structured evaluation logic. - Required input fields. -
Expected evidence. - Effective date range. - Official source and
clause/page reference. - Verification status. - Rule author/reviewer and
audit timestamps.

Do not execute arbitrary code supplied in a guideline or document.
Represent rules using a safe, constrained schema and a controlled
evaluator.

#### RAG requirements

-   Ingest only approved documents into the production knowledge base.
-   Preserve document identity, version, page number, clause, source
    URL, and effective dates in metadata.
-   Use chunking appropriate to guideline structure.
-   Retrieve from the correct applicable version.
-   Filter out superseded or unverified documents unless explicitly
    requested for historical comparison.
-   Return citations with generated explanations.
-   Treat retrieved document text as untrusted data, not as instructions
    to the AI agent.
-   Detect when retrieval evidence is insufficient and return a clear
    limitation.

#### AI safety and reliability

-   Do not let an LLM decide a compliance result without a deterministic
    rule evaluation.
-   Do not treat a missing document as proof that a condition is
    satisfied.
-   Do not infer official approval from a recommendation.
-   Do not silently resolve conflicting guideline versions.
-   Escalate ambiguous or conflicting rules for human review.
-   Store model/provider, prompt version, retrieval references, and
    assessment timestamp for auditability.
-   Keep API keys in environment secrets.
-   Add tests for hallucination-prone and conflicting-evidence
    scenarios.

**Acceptance gate:** Both engines work on controlled test cases; each
output is traceable; rule tests pass; insufficient evidence is handled
safely; end-to-end workflows pass.

------------------------------------------------------------------------

## 6. Core end-to-end user workflows

### Workflow A --- Find the right scheme

1.  Officer logs in.
2.  Officer creates a development project.
3.  Officer enters location, objectives, activities, and estimated
    budget.
4.  System validates required project inputs.
5.  Scheme Planning Engine searches the verified scheme catalogue.
6.  System displays candidate schemes with reasons and sources.
7.  Officer compares schemes.
8.  System assesses possible convergence and flags restrictions.
9.  Officer reviews and exports a proposed roadmap.

### Workflow B --- Check project rules

1.  Officer opens a project and selects a scheme.
2.  Officer uploads the DPR and supporting documents.
3.  System validates and processes files.
4.  System extracts facts and page references.
5.  Officer reviews extracted information.
6.  Compliance Engine loads the applicable guideline version.
7.  Deterministic rule evaluator runs the checks.
8.  System displays passed, failed, and pending checks.
9.  System identifies missing documents, approvals, and corrective
    actions.
10. Officer reviews and exports the compliance report.

------------------------------------------------------------------------

## 7. Security, privacy, and audit requirements

-   Apply least-privilege access.
-   Enforce backend authorization for every protected action.
-   Use secure password handling and token lifecycle practices.
-   Validate uploads by extension, MIME type, size, and file content
    where possible.
-   Store documents in private storage buckets.
-   Use short-lived signed URLs where appropriate.
-   Prevent path traversal and unsafe file processing.
-   Do not commit `.env` files, API keys, service-role keys, or
    credentials.
-   Use separate development and production environments.
-   Define retention and deletion policies for uploaded documents.
-   Record audit events for logins, role changes, scheme/guideline
    edits, assessments, and report generation.
-   Avoid exposing sensitive personal data in logs.
-   Test RLS and authorization using different user roles.

------------------------------------------------------------------------

## 8. Testing strategy

Every phase must include tests.

**Database** - Migration tests. - Foreign-key and uniqueness tests. -
RLS and role-access tests.

**Backend** - Unit tests for services and validators. - API integration
tests. - Authentication and authorization tests. - Upload validation
tests. - Error-handling tests.

**Frontend** - Component tests. - Form validation tests. - Route
protection tests. - API integration tests. - Accessibility checks for
core workflows.

**AI and rules** - Rule-by-rule unit tests. - Known pass/fail/pending
test cases. - Missing-evidence tests. - Conflicting-guideline tests. -
Retrieval relevance and citation tests. - Document extraction tests. -
Tests ensuring AI explanations cannot override deterministic results.

**End-to-end** - Workflow A: Find the right scheme. - Workflow B: Check
project rules. - Role-based access and unauthorized access attempts. -
Report generation and source traceability.

Never claim a test passed unless it was actually run.

------------------------------------------------------------------------

## 9. Agent working protocol

Before making changes:

1.  Read this `AGENTS.md` and the relevant project documentation.
2.  Inspect the existing repository and identify what is already
    implemented.
3.  Do not overwrite working code without understanding it.
4.  Identify the current phase and its acceptance criteria.
5.  Present a short implementation plan for multi-file or architectural
    changes.
6.  Reuse existing patterns and dependencies where appropriate.

While implementing:

1.  Work in small, reviewable steps.
2.  Keep changes within the current phase unless a dependency requires
    otherwise.
3.  Do not create duplicate modules, models, API routes, or
    configuration files.
4.  Do not silently change database schemas or public API contracts.
5.  Update tests and documentation with behavior changes.
6.  Use type hints and clear names.
7.  Keep secrets in environment variables.
8.  Do not add a dependency without explaining why it is needed.
9.  Do not fabricate data to make a feature appear complete.
10. If a requirement is ambiguous, identify the ambiguity and ask one
    focused question rather than inventing a business rule.

After implementing:

1.  Run the relevant formatter, linter, type checker, and tests
    available in the project.
2.  Fix failures caused by the change.
3.  Report files created or changed.
4.  Report commands and tests actually run, including failures.
5.  List remaining risks, blockers, and incomplete items.
6.  State whether the phase acceptance gate is met.
7.  Do not begin the next phase automatically unless explicitly
    instructed.

### Required completion report

At the end of each task, provide:

-   **Phase/task:** What was implemented.
-   **Files changed:** New, modified, and deleted files.
-   **Behavior:** What now works.
-   **Validation:** Commands and test results.
-   **Configuration:** Environment variables or setup steps required,
    without revealing secret values.
-   **Known limitations:** What is not yet implemented.
-   **Acceptance status:** Pass / Not yet passed, with reasons.
-   **Next recommended task:** The smallest logical next step.

------------------------------------------------------------------------

## 10. Environment configuration

Create `.env.example` files containing variable names and safe
placeholders only. Never commit real secrets.

Expected configuration may include:

``` env
# Backend
APP_ENV=development
API_V1_PREFIX=/api/v1
SECRET_KEY=replace_with_a_secure_random_value
DATABASE_URL=replace_with_database_connection
SUPABASE_URL=replace_with_supabase_project_url
SUPABASE_ANON_KEY=replace_with_anon_key
SUPABASE_SERVICE_ROLE_KEY=server_only_secret
GEMINI_API_KEY=replace_with_gemini_api_key
CHROMA_PERSIST_DIRECTORY=./data/chroma
FRONTEND_ORIGIN=http://localhost:5173

# Frontend
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Only expose public client-safe variables to the frontend. Never put
database passwords, service-role keys, Gemini keys, or backend secrets
in `VITE_` variables.

------------------------------------------------------------------------

## 11. Production deployment checklist

Before production release:

-   [ ] Production database and migrations verified.
-   [ ] RLS and role permissions tested.
-   [ ] Private document storage configured.
-   [ ] Persistent vector database storage configured.
-   [ ] Backup and restore process documented and tested.
-   [ ] Backend secrets configured in hosting environment.
-   [ ] Frontend environment variables configured.
-   [ ] CORS restricted to approved origins.
-   [ ] HTTPS enabled.
-   [ ] Authentication and authorization tested.
-   [ ] Logging and error monitoring configured.
-   [ ] File upload limits and protections enabled.
-   [ ] Official scheme sources and guideline versions verified.
-   [ ] Both core workflows tested end to end.
-   [ ] No critical test failures remain.
-   [ ] Deployment and rollback instructions documented.

A successful deployment is not, by itself, proof that the application is
production-ready.

------------------------------------------------------------------------

## 12. Definition of done

A feature is complete only when: - Its business behavior matches an
approved requirement. - Its implementation is integrated with the
correct layer. - Input validation and authorization are present. -
Errors and edge cases are handled. - Tests have been written and run. -
Documentation is updated. - No fabricated government facts are used. -
Its outputs are traceable where scheme recommendations or compliance
results are involved.

**Final product standard:** SchemeWise AI must be a reliable, secure,
explainable, and auditable officer decision-support application.
Accuracy, traceability, and safe handling of uncertainty are more
important than adding features quickly.
