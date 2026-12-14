# Data Flow and Data Relationship Planning

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Companions: [`../database/er-model.md`](../database/er-model.md),
[`component-architecture.md`](component-architecture.md)

## 1. Context diagram

```mermaid
flowchart LR
    Officer["Authorised officer<br/>district / block / panchayat"] -->|"credentials, project data, documents, review"| SW["SchemeWise AI"]
    Admin["Catalogue administrator / verifier"] -->|"source records, guidelines, rules, verification"| SW
    Auditor["Auditor"] -->|"read / export request"| SW
    SW -->|"recommendations, compliance findings, reports"| Officer
    SW -->|"review queue, verification state"| Admin
    SW -->|"traceable reports, audit events"| Auditor
    Gov["Official government sources"] -->|"published guidelines and G.O.s"| Admin
    SW -->|"embedding and explanation requests"| Gemini["Gemini API"]
    Gemini -->|"candidate facts, prose explanations"| SW
    SW -->|"vectors + chunk ids"| Chroma["ChromaDB"]
    SW -->|"private documents"| Storage["Supabase Storage"]
    SW <-->|"system of record"| DB["Supabase PostgreSQL"]
```

External AI receives only the minimum necessary text/citations. It never receives
credentials, service-role keys, or authorization authority. Retrieved document
text is untrusted data, not instructions.

## 2. Level 1 data flow

```mermaid
flowchart TB
    subgraph Inputs
        I1["Officer project input"]
        I2["DPR and supporting documents"]
        I3["Official guidelines / G.O.s"]
        I4["Officer fact review"]
    end

    subgraph Processing
        P1["Authentication and scope resolution"]
        P2["Project validation"]
        P3["Document validation + extraction"]
        P4["Catalogue verification"]
        P5["Engine A planning"]
        P6["Engine B compliance"]
        P7["Report assembly"]
        P8["Audit append"]
    end

    subgraph Stores
        D1["PostgreSQL"]
        D2["Supabase Storage"]
        D3["ChromaDB"]
    end

    subgraph Outputs
        O1["Recommendations / comparison / convergence / roadmap"]
        O2["PASS / FAIL / PENDING + missing items"]
        O3["Planning and compliance reports"]
        O4["Audit trail"]
    end

    I1 --> P1 --> P2 --> D1
    P2 --> P5
    I2 --> P3 --> D2
    P3 --> D1
    I4 --> P6
    I3 --> P4 --> D1
    D1 --> P5
    D1 --> P6
    D1 --> D3
    D3 --> P5
    D3 --> P6
    P5 --> O1
    P6 --> O2
    O1 --> P7
    O2 --> P7
    P7 --> D1
    P7 --> O3
    P1 --> P8
    P2 --> P8
    P3 --> P8
    P4 --> P8
    P5 --> P8
    P6 --> P8
    P7 --> P8
    P8 --> D1
    D1 --> O4
```

## 3. Data stores

| Store | Contents | Classification | Retention |
|---|---|---|---|
| PostgreSQL `public` schema | Identity/authorization profiles, catalogue, guidelines, rules, projects, document metadata, facts, runs, results, reports, audit | Confidential; some personal data in officer profiles | Per approved policy; audit and reports retained |
| Supabase Storage (private) | DPRs, estimates, approvals, supporting evidence | Confidential | Per document retention policy |
| ChromaDB | Embeddings + `document_chunk` IDs + retrieval metadata | Derived; no sole copy of text | Rebuildable from PostgreSQL |
| Browser memory | Session token, currently viewed data | Ephemeral | Cleared on sign-out |
| Logs/metrics | Request metadata, errors, latency | Operational; redacted | Short operational retention |

No production state is stored on the API host's local disk. Temporary extraction
files are deleted after processing and are never treated as the source of truth.

## 4. Data relationship planning diagram

This is a planning view of the implemented schema. The canonical, table-by-table
model is [`docs/database/er-model.md`](../database/er-model.md); the executable
source is `backend/migrations/0001–0007`.

```mermaid
erDiagram
    DEPARTMENTS ||--o{ USERS : employs
    USERS ||--o{ USER_ROLES : holds
    ROLES ||--o{ USER_ROLES : grants
    USERS ||--|| OFFICER_PROFILES : has

    DISTRICTS ||--o{ BLOCKS : contains
    BLOCKS ||--o{ PANCHAYATS : contains

    SCHEMES ||--o{ SCHEME_VERSIONS : versioned_as
    SCHEMES }o--o{ SCHEME_CATEGORIES : categorised
    SCHEME_VERSIONS ||--o{ ELIGIBILITY_CRITERIA : declares
    SCHEME_VERSIONS ||--o{ PERMITTED_ACTIVITIES : permits
    SCHEME_VERSIONS ||--o{ RESTRICTIONS : restricts
    SCHEME_VERSIONS ||--o{ FUNDING_CONDITIONS : funds
    SCHEME_VERSIONS ||--o{ REQUIRED_DOCUMENTS : requires

    SOURCE_RECORDS ||--o{ GUIDELINE_DOCUMENTS : publishes
    GUIDELINE_DOCUMENTS ||--o{ GUIDELINE_CLAUSES : contains
    GUIDELINE_CLAUSES ||--o{ DOCUMENT_CHUNKS : chunked_into
    SCHEME_VERSIONS ||--o{ GUIDELINE_DOCUMENTS : governed_by
    GUIDELINE_CLAUSES ||--o{ RULES : cited_by
    SCHEME_VERSIONS ||--o{ RULE_SETS : defines
    RULE_SETS ||--o{ RULES : contains

    PROJECTS ||--o{ PROJECT_LOCATIONS : located_at
    PROJECTS ||--o{ PROJECT_OBJECTIVES : pursues
    PROJECTS ||--o{ PROJECT_BUDGETS : budgets
    PROJECTS ||--o{ PROJECT_ACTIVITIES : performs
    PROJECTS ||--o{ PROJECT_DOCUMENTS : uploads
    PROJECT_DOCUMENTS ||--o{ DOCUMENT_PAGES : pages
    DOCUMENT_PAGES ||--o{ EXTRACTED_FACTS : sources

    PROJECTS ||--o{ PLANNING_RUNS : planned_by
    PLANNING_RUNS ||--o{ RECOMMENDATIONS : ranks
    RECOMMENDATIONS ||--o{ RECOMMENDATION_CITATIONS : evidenced_by
    PROJECTS ||--o{ COMPARISONS : compares
    PROJECTS ||--o{ CONVERGENCE_ASSESSMENTS : assessed_for
    PROJECTS ||--o{ ROADMAPS : roadmap_for

    PROJECTS ||--o{ ASSESSMENT_RUNS : assessed_by
    SCHEME_VERSIONS ||--o{ ASSESSMENT_RUNS : against
    RULE_SETS ||--o{ ASSESSMENT_RUNS : using
    ASSESSMENT_RUNS ||--o{ CHECK_RESULTS : yields
    RULES ||--o{ CHECK_RESULTS : evaluated_as
    ASSESSMENT_RUNS ||--o{ ASSESSMENT_MISSING_ITEMS : reveals
    ASSESSMENT_RUNS ||--o{ OFFICER_REVIEWS : reviewed_by

    PROJECTS ||--o{ REPORTS : reported_in
    ASSESSMENT_RUNS ||--o{ REPORTS : snapshotted_in
    USERS ||--o{ AUDIT_EVENTS : acts
```

### 4.1 Relationship invariants

| Invariant | Enforcement |
|---|---|
| Every compliance result belongs to a run and a rule | FK + `NOT NULL` |
| Every rule citation resolves to a clause/version/page range | FK + publish validation |
| Only one verified rule set per scheme version/effective range | Exclusion constraint/trigger |
| Superseded versions remain resolvable for old reports | Versioned rows; no destructive delete |
| Convergence is unordered and unique per pair | Canonical pair ordering + unique constraint |
| Issued report snapshots are immutable | Trigger |
| Scope matches the project location | RLS + service authorization |
| Synthetic data never reaches production views | `is_synthetic` + environment guard |

## 5. Workflow A data flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as React UI
    participant API as FastAPI
    participant DB as PostgreSQL
    participant V as ChromaDB
    participant AI as Gemini
    UI->>API: Project data + planning request
    API->>DB: Verify principal, role, scope
    API->>DB: Read project aggregate
    API->>DB: Insert planning_run (queued)
    API->>DB: Query verified effective scheme versions
    API->>V: Retrieve passage embeddings (filtered metadata)
    V-->>API: Chunk IDs + distances + citation refs
    API->>DB: Load clause/document metadata for retrieved chunks
    API->>API: Deterministic filters + scoring
    API->>AI: Explain/rank prose for fixed candidates
    AI-->>API: Schema-validated explanation
    API->>DB: Persist recommendations, citations, run status
    API-->>UI: Candidate list + exclusions + limitations
    UI->>API: Compare / assess convergence / roadmap
    API->>DB: Read verified rules and industry stages
    API->>DB: Persist comparison, convergence, roadmap
    API-->>UI: Results with citations
    UI->>API: Generate report
    API->>DB: Snapshot content + metadata
    API->>DB: Append audit events
    API-->>UI: Report reference
```

Trust rules:

- The frontend never computes or overrides a score, exclusion, or convergence
  outcome.
- The AI receives fixed candidates/statuses and cannot add an unknown scheme.
- A citation is assembled from PostgreSQL metadata, not generated from model
  prose.

## 6. Workflow B data flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as React UI
    participant API as FastAPI
    participant S as Supabase Storage
    participant X as PyMuPDF / Tesseract
    participant DB as PostgreSQL
    participant E as Evaluator
    participant V as ChromaDB
    participant AI as Gemini
    UI->>API: Upload DPR
    API->>API: Validate extension, MIME, content, size, checksum
    API->>S: Store in private bucket
    API->>DB: project_documents (extracting)
    API->>X: Extract pages; OCR only where needed
    X-->>API: Page text + method + failures
    API->>DB: document_pages
    API->>AI: Extract candidate facts with page refs
    AI-->>API: Facts + confidence + page
    API->>DB: extracted_facts (extracted)
    UI->>API: Officer confirms/corrects facts
    API->>DB: extracted_facts review fields only
    UI->>API: Start compliance run
    API->>DB: Resolve verified rule set (conflict => needs_review)
    API->>V: Retrieve clause evidence for rules
    V-->>API: Chunk IDs + metadata
    API->>DB: Load clauses/pages
    API->>E: Rules + resolved inputs + evidence
    E-->>API: One PASS/FAIL/PENDING per rule
    API->>DB: check_results + missing_items (transaction)
    API->>AI: Explain fixed outcomes
    AI-->>API: Prose explanation
    API->>API: Consistency guard; discard contradictions
    API->>DB: Explanations + run completed
    API-->>UI: Checks + missing items + citations
    UI->>API: Officer review + report
    API->>DB: officer_reviews + immutable report + audit
    API-->>UI: Report reference
```

## 7. Trust boundaries and data handling

| Boundary | Trust | Handling |
|---|---|---|
| Officer input | Untrusted | Pydantic validation; never interpolated as instructions |
| Uploaded document text | **Untrusted** | Data only; prompt-injection tests; no code execution |
| Retrieved clauses | **Untrusted** | Quoted with citation; never parsed into executable logic |
| LLM output | Untrusted | Schema-validated; no status writes; consistency check |
| Catalogue rows | Trusted only when `verified` | Production filters + effective-date filter |
| Browser | Untrusted | Backend authorization authoritative; UI hiding is cosmetic |
| Logs | Sensitive | Redact tokens, secrets, document text, personal identifiers |

## 8. Data lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingVerification: submit source + metadata
    PendingVerification --> Verified: reviewer checks source and clause
    PendingVerification --> Rejected: evidence missing/mismatch
    Verified --> Superseded: newer version verified
    Superseded --> [*]: retained for historical reports
    Draft --> Quarantined: validation failure
    Quarantined --> [*]: deleted per retention policy
```

For project documents:

```text
uploaded -> validating -> extracting -> extracted
                  |            |
                  v            v
               failed      quarantined
```

A failed/quarantined document is excluded from assessment and shown to the
officer with a corrective action.

## 9. Audit data flow

Audit events are emitted for:

- sign-in/session bootstrap;
- role/scope changes and user deactivation;
- scheme/guideline/rule authoring, review, verification, supersession;
- document upload, extraction failure, quarantine, deletion;
- planning run start/completion/failure;
- compliance run start/completion/failure;
- officer review and disagreement;
- report generation, issuance, and export.

Each event contains: actor, action, resource type/id, request ID, timestamp,
before/after (redacted), and outcome. Audit events are append-only and readable
only by `admin`/`auditor`.

## 10. Report reproduction chain

A report must reproduce without calling an LLM or re-reading a mutable
catalogue:

```text
report.content_snapshot
  ├─ run inputs and project facts snapshot
  ├─ scheme_version_ids and rule_set_id (with version numbers)
  ├─ recommendations/check_results as resolved
  ├─ citations: document version + clause + page range + source record
  ├─ model provider/name + prompt version + retrieval snapshot IDs
  └─ assessment timestamp + data-mode label + limitations
```

If a link is missing, the report is incomplete and must be displayed as such.
