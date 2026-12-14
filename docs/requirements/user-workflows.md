# User Workflows

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Companions: [`functional-requirements.md`](functional-requirements.md),
[`user-roles.md`](user-roles.md)

These workflows describe the intended end-to-end behaviour. They are design
specifications, not evidence that the workflow is implemented. No workflow below
grants an administrative approval.

## 1. Workflow map

```mermaid
flowchart LR
    A[Officer signs in] --> B[Create or open project]
    B --> C{What does the officer need?}
    C -->|Find funding| D[Workflow A: Plan schemes]
    C -->|Check a proposal| E[Workflow B: Assess compliance]
    C -->|Administer catalogue| F[Workflow C: Verify data]
    D --> G[Planning report]
    E --> H[Compliance report]
    G --> I[Human review and decision]
    H --> I
    F --> J[Verified catalogue version]
    J --> D
    J --> E
    I --> K[Audit trail]
```

## 2. Workflow A — Find the right scheme

### 2.1 Goal

Given a development project, produce an evidence-backed shortlist of verified
schemes, a comparison, a convergence assessment, and a draft roadmap. The
officer decides what to pursue.

### 2.2 Actors and preconditions

| Actor | Responsibility |
|---|---|
| Officer (district/block/panchayat) | Enters project facts, reviews candidates, exports the draft |
| Scheme Planning Engine | Discovers, filters, ranks, compares, assesses convergence, drafts roadmap |
| Admin/verifier | Ensures the catalogue versions used are verified and effective |
| Auditor | Read-only review of the run and report |

Preconditions:

- The officer is authenticated, active, and authorized in the project's scope.
- The project exists and has at least title, location, objectives, activities,
  and estimated cost.
- The catalogue contains at least one **verified** scheme version effective on
  the assessment date. If not, the workflow ends with a labelled "no verified
  catalogue" state.

### 2.3 Steps

| # | Actor | Action / system behaviour | Data written |
|---|---|---|---|
| A1 | Officer | Signs in; backend verifies token and loads roles/scope | `audit_events` |
| A2 | Officer | Creates or opens a project | `projects`, `project_locations`, `project_objectives`, `project_budgets`, `project_activities` |
| A3 | System | Validates mandatory fields, dates, amounts, and location references | Validation errors; no partial project |
| A4 | Officer | Optionally adds a natural-language project description | `projects.description` |
| A5 | System | Starts a `planning_runs` row with input snapshot, model, prompt version, and assessment date | `planning_runs` |
| A6 | Engine A | Normalises activities and extracts candidate attributes; low-confidence extraction is flagged for review | Extraction records / run inputs |
| A7 | Engine A | Retrieves verified, effective scheme versions and guideline passages | Retrieval snapshot |
| A8 | Engine A | Applies deterministic exclusion filters (level, geography, activities, mandatory known criteria) | Exclusions with reasons |
| A9 | Engine A | Ranks surviving candidates with an explainable score breakdown | `recommendations` |
| A10 | Engine A | Attaches citations and source metadata | `recommendation_citations` |
| A11 | Officer | Reviews candidates, exclusions, and explanations | No engine mutation |
| A12 | Officer | Selects two or more candidates and requests comparison | `comparisons`, `comparison_items` |
| A13 | Engine A | Compares eligibility, funding, permitted activities, restrictions, documents, and approvals | Comparison result |
| A14 | Officer | Requests a convergence assessment for a candidate pair | `convergence_assessments` |
| A15 | Engine A | Looks up explicit verified convergence rules; absent rules produce `insufficient_evidence`; restricted/prohibited rules are quoted | Convergence result with citations |
| A16 | Officer | Requests a draft roadmap | `roadmaps`, `roadmap_stages` |
| A17 | Engine A | Builds stages from verified timeline stages and required documents; missing data is shown as a gap | Roadmap with gaps |
| A18 | Officer | Reviews and exports a planning report | `reports` snapshot |
| A19 | System | Records report issuance and export audit events | `audit_events` |

### 2.4 Output contract

| Output | Required content |
|---|---|
| Recommended schemes | Scheme name, version, level, department, relevance score, score breakdown, eligibility overview, funding, source, verification status, effective dates |
| Excluded candidates | Reason code, human-readable reason, scheme version, source |
| Comparison | Criteria aligned by row; funding/conditions; missing data called out |
| Convergence | `permitted` / `restricted` / `prohibited` / `insufficient_evidence`; conditions, max combined share, clause citation |
| Roadmap | Ordered stages, dependencies, approvals, documents, authority, source; gaps explicitly marked |
| Report | Run inputs, outputs, citations, model/prompt version, assessment date, data-mode caveat, "decision support only" statement |

### 2.5 Failure and exception paths

| Condition | Behaviour |
|---|---|
| No verified scheme effective on the date | `insufficient_evidence`; show failed queries and catalogue status; do not invent alternatives |
| Activity not in approved vocabulary | Candidate flagged; officer can correct the project or request a vocabulary update |
| Mandatory criterion has no machine evaluable rule | Show as a manual check; do not score it as satisfied |
| Two verified catalogue versions conflict | Stop the run as `needs_review`; show both versions |
| Convergence rule missing | `insufficient_evidence`; never assume convergence is allowed |
| LLM explanation unavailable | Keep deterministic ranking/exclusions; display "explanation unavailable" |
| Officer lacks scope | `403`/not found; no project data returned |

### 2.6 Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Officer
    participant UI as React UI
    participant API as FastAPI
    participant DB as PostgreSQL
    participant RAG as Retrieval / Chroma
    participant LLM as Gemini (explanation only)
    Officer->>UI: Open project and request planning
    UI->>API: POST /planning/runs
    API->>DB: Verify role + scope; load project
    API->>DB: Create planning_run (queued)
    API->>DB: Retrieve verified, effective schemes
    API->>RAG: Retrieve guideline passages with filters
    RAG-->>API: Chunks + document/clause/page metadata
    API->>API: Deterministic filters and ranking
    API->>LLM: Explain resolved result and cite evidence
    LLM-->>API: Explanation (schema-validated)
    API->>DB: Persist recommendations, citations, run status
    API-->>UI: Recommendations + exclusions + citations
    Officer->>UI: Compare schemes / assess convergence
    UI->>API: POST /planning/comparisons or /convergence
    API->>DB: Evaluate explicit convergence rules
    API-->>UI: Result + citations or insufficient_evidence
    Officer->>UI: Export draft report
    UI->>API: POST /reports
    API->>DB: Snapshot run into immutable report
    API-->>UI: Report reference
```

## 3. Workflow B — Check a project against scheme rules

### 3.1 Goal

Given a project, an explicitly selected scheme version, and a DPR/supporting
documents, produce deterministic `PASS`/`FAIL`/`PENDING` checks, missing items,
corrective actions, and an evidence-cited compliance report.

### 3.2 Preconditions

- The project exists and the officer has write access within scope.
- The selected scheme version is verified and effective.
- An applicable verified rule set exists; if multiple verified rule sets
  conflict, the run stops as `needs_review`.
- At least the DPR is uploaded; missing supporting documents are allowed but
  produce missing-item findings, not a pass.

### 3.3 Steps

| # | Actor | Action / system behaviour | Data written |
|---|---|---|---|
| B1 | Officer | Opens the project and selects a scheme version | Selection recorded on the run |
| B2 | Officer | Uploads DPR and supporting documents | `project_documents` |
| B3 | System | Validates type, MIME, content, size, checksum; stores privately | Upload status, checksum |
| B4 | System | Extracts text with PyMuPDF; OCR only pages without a usable text layer | `document_pages` |
| B5 | System | Extracts candidate facts with page references, method, and confidence | `extracted_facts` |
| B6 | Officer | Reviews extracted facts; confirms, corrects, or rejects | Fact review status and note |
| B7 | System | Resolves the applicable verified rule set and effective dates; conflicts stop the run | `assessment_runs` |
| B8 | Engine B | Resolves inputs using project fields first, then confirmed/corrected facts, then high-confidence extracted facts | Resolved input snapshot |
| B9 | Engine B | Evaluates every rule deterministically with three-valued logic | `check_results` |
| B10 | Engine B | Applies the evidence gate: a logical `PASS` without required evidence becomes `PENDING` | Check status + missing item |
| B11 | Engine B | Identifies missing documents, approvals, financial inputs, and data | `assessment_missing_items` |
| B12 | System | Generates citations (rule, guideline version, clause, page range) | Citation links |
| B13 | LLM | Explains the resolved results; cannot change a status | Explanation fields only |
| B14 | Officer | Reviews findings, records a note or disagreement | `officer_reviews` |
| B15 | Officer | Generates and exports the compliance report | `reports` snapshot |
| B16 | System | Records assessment, review, and export audit events | `audit_events` |

### 3.4 Status semantics

| Status | Meaning | UI requirement |
|---|---|---|
| `PASS` | Rule evaluated true against confirmed inputs and required evidence exists | Green text + check icon + citation |
| `FAIL` | Rule evaluated false; offending values recorded | Red text + cross icon + correction hint |
| `PENDING` | Input missing, unconfirmed, low confidence, evidence absent, or rule cannot be resolved | Amber text + clock icon + named missing item |

`PENDING` is never rendered as a soft pass. A failed run or conflicting rule set
is not converted into `PENDING`.

### 3.5 Output contract

| Output | Required content |
|---|---|
| Assessment summary | Run status, scheme version, rule set version, assessment date, data mode, limitation statement |
| Check results | Rule code, category, severity, status, reason, inputs used, citation |
| Missing items | Type, description, required document/approval, corrective action, blocking flag |
| Evidence | Document, page, clause, extraction method, confidence |
| Officer review | Reviewer, note, disagreement flag, timestamp; does not mutate statuses |
| Report | Immutable snapshot, all above, model/prompt metadata, "not an approval" statement |

### 3.6 Failure and exception paths

| Condition | Behaviour |
|---|---|
| No rule set | `needs_review`; no compliance conclusion |
| Two verified rule sets conflict | `needs_review`; both listed; no evaluation |
| DPR missing | Run may start for document-gap analysis, but no rule requiring the DPR may `PASS` |
| OCR failure | Page marked failed; dependent rules `PENDING`; error visible |
| Low-confidence extracted fact | Officer confirmation required; otherwise `PENDING` |
| Rule is malformed | `InvalidRuleError`; run `failed` or `needs_review`; never a silent `PENDING` |
| LLM explanation contradicts status | Explanation discarded and logged; status unchanged |
| Officer disagrees | Review recorded; status unchanged; disagreement visible in report |
| Document is outside scope | `403`; no signed URL issued |

### 3.7 Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Officer
    participant UI as React UI
    participant API as FastAPI
    participant Store as Supabase Storage
    participant Extract as PyMuPDF / Tesseract
    participant DB as PostgreSQL
    participant Eval as Deterministic Evaluator
    participant LLM as Gemini (explanation only)
    Officer->>UI: Select scheme and upload DPR
    UI->>API: POST /projects/{id}/documents
    API->>API: Validate type, size, MIME, checksum
    API->>Store: Store in private bucket
    API->>DB: project_documents.upload_status = extracting
    API->>Extract: Extract pages (text; OCR only if needed)
    Extract-->>API: Page text + method
    API->>DB: Save document_pages + extracted_facts
    Officer->>UI: Review and confirm facts
    UI->>API: PATCH /documents/{id}/facts/{fact}
    API->>DB: Update review status (not confidence)
    Officer->>UI: Run compliance
    UI->>API: POST /compliance/runs
    API->>DB: Resolve verified rule set and inputs
    alt conflicting rule sets
        API->>DB: Mark run needs_review
        API-->>UI: Cannot evaluate; both rule sets listed
    else one valid rule set
        API->>Eval: Evaluate all rules with resolved inputs
        Eval-->>API: PASS / FAIL / PENDING + reasons
        API->>DB: Persist check_results + missing_items
        API->>LLM: Explain fixed results (read-only statuses)
        LLM-->>API: Explanation
        API->>API: Consistency check; discard contradictions
        API-->>UI: Results + citations + missing items
    end
    Officer->>UI: Record review and export report
    UI->>API: POST /reports
    API->>DB: Immutable snapshot
    API-->>UI: Report reference
```

## 4. Workflow C — Verify catalogue and guidelines (admin)

### 4.1 Goal

Admit official scheme and guideline data with provenance, review it, and make it
available to the engines only when verified.

### 4.2 Steps

| # | Actor | Action / system behaviour |
|---|---|---|
| C1 | Admin | Creates a `source_records` row: publisher, URL, GO number, retrieval date, checksum |
| C2 | Admin | Uploads or links the guideline document and records effective dates, language, and version |
| C3 | Admin | Adds clauses and page ranges; chunks are generated for retrieval |
| C4 | Admin | Enters human-readable criteria, activities, restrictions, funding conditions, documents, and authorities |
| C5 | Admin | Creates a rule set and rules with required inputs and allow-listed expressions |
| C6 | Reviewer | Checks title, dates, amounts, clauses, page numbers, and source |
| C7 | Reviewer | Marks the document and rule set `verified`; author ≠ reviewer enforced |
| C8 | System | Writes audit events; invalidates stale vectors; makes the version retrievable |
| C9 | Admin | Supersedes an older version without deleting it; historical reports remain reproducible |

### 4.3 Rejection and conflict handling

| Condition | Behaviour |
|---|---|
| Source missing or URL unverifiable | Cannot become `verified` |
| Clause/page mismatch | Verification rejected with a review note |
| Same scheme has conflicting verified versions | New assessments stop as `needs_review` until resolved |
| Rule expression invalid | Rule set cannot be published; validator reports the node path |
| Re-uploaded document checksum differs | Treated as a new version; old version retained |

## 5. Workflow D — Report review and audit

1. Auditor opens a report within authorized scope.
2. System shows the immutable snapshot, citations, rule-set version, model and
   prompt metadata, data mode, and any officer disagreement.
3. Auditor follows a citation to its guideline version, clause, and page range.
4. Auditor exports the report; export is audited.
5. Auditor cannot edit the report or the underlying check results.

## 6. Cross-cutting states

| State | Owner | Visible behaviour |
|---|---|---|
| `draft` | Officer | Editable; not eligible for a final report |
| `planning` | System | Planning run in progress; no final recommendation yet |
| `compliance_review` | Officer | Results available; officer review pending |
| `roadmap_ready` | Officer | Draft roadmap available |
| `archived` | Officer/admin | Read-only; retained for audit |
| `queued`, `running`, `completed`, `failed`, `needs_review` | Run | Progress and failure are explicit; no partial result is called complete |

## 7. Human decision boundary

Every workflow ends at a **draft** or a **reviewable finding set**. The officer
or the competent authority remains responsible for:

- verifying the factual basis and the applicable guideline version;
- resolving conflicts and missing evidence;
- making the administrative or financial decision;
- signing and submitting anything outside this system.

The UI and exports must state this boundary wherever a recommendation or
compliance result is shown.
