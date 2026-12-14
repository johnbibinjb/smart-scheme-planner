# Core Engine Architecture

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Companions: [`component-architecture.md`](component-architecture.md),
[`../business-rules/rule-model.md`](../business-rules/rule-model.md)

## 1. Two engines, one shared kernel

```mermaid
flowchart TB
    subgraph Shared["Shared kernel"]
        S1["Catalogue access"]
        S2["Evidence and retrieval"]
        S3["Project facts"]
        S4["Audit and run context"]
        S5["AI adapters (explain / extract)"]
    end

    subgraph A["Engine A — Scheme Planning"]
        A1["A1 Requirement Analyzer"]
        A2["A2 Scheme Discovery"]
        A3["A3 Scheme Matching"]
        A4["A4 Recommendation"]
        A5["A5 Comparison"]
        A6["A6 Convergence Assessment"]
        A7["A7 Roadmap Generator"]
        A1 --> A2 --> A3 --> A4
        A4 --> A5
        A4 --> A6
        A4 --> A7
    end

    subgraph B["Engine B — Eligibility and Compliance"]
        B1["B1 DPR Processor"]
        B2["B2 Information Extraction"]
        B3["B3 Fact Verification"]
        B4["B4 Guideline Retrieval"]
        B5["B5 Eligibility Rule Evaluator"]
        B6["B6 Financial Compliance Validator"]
        B7["B7 Document Compliance Checker"]
        B8["B8 Missing Requirement Detector"]
        B9["B9 Compliance Report Generator"]
        B1 --> B2 --> B3 --> B5
        B4 --> B5
        B5 --> B6
        B5 --> B7
        B6 --> B8
        B7 --> B8
        B5 --> B9
        B8 --> B9
    end

    A2 --> S1
    A2 --> S2
    A1 --> S3
    A4 --> S5
    B1 --> S5
    B2 --> S5
    B3 --> S3
    B4 --> S2
    B4 --> S1
    A4 --> S4
    B9 --> S4
```

The engines are independent Python packages with separate request/result
contracts. They share read-only catalogue and evidence services, never each
other's orchestration or mutable state.

| Rule | Consequence |
|---|---|
| Engine A must not import Engine B, and vice versa | Each can be tested, deployed, and disabled independently |
| Shared code lives in a small kernel | Catalogue, retrieval, audit, and types are identical where they must be |
| PostgreSQL is the system of record | Both engines persist traceable runs and results |
| Rules decide; AI explains | Only the deterministic evaluator writes compliance statuses |
| Missing evidence is `PENDING` | Neither engine fills gaps with a guess |

## 2. Engine A — Scheme Planning

### 2.1 Components

| Component | Input | Output | Deterministic? |
|---|---|---|---|
| A1 Requirement Analyzer | Project fields + optional description | Normalised project profile, activities, constraints, extraction provenance | Hybrid: deterministic normalisation first; LLM only proposes, with confidence |
| A2 Scheme Discovery | Project profile, assessment date, catalogue filters | Candidate scheme versions + retrieval evidence | Yes for filters; vector retrieval is ranked |
| A3 Scheme Matching | Candidates + eligibility/restriction data | Included/excluded candidates with reason codes | **Yes** |
| A4 Recommendation | Included candidates | Ranked recommendations + score breakdown + citations | **Yes** scoring formula; LLM writes prose only |
| A5 Comparison | Two or more scheme versions | Criterion-aligned comparison, missing data | **Yes** |
| A6 Convergence | Scheme-version pair + project context | `permitted`/`restricted`/`prohibited`/`insufficient_evidence` + clauses | **Yes** from explicit `convergence_rules` |
| A7 Roadmap | Selected scheme(s), timeline stages, documents, approvals | Draft staged roadmap with dependencies and gaps | **Yes** from catalogue data; LLM may phrase explanations |

### 2.2 Internal flow

```mermaid
flowchart LR
    R["Planning request"] --> A1["A1 Analyze requirements"]
    A1 --> A2["A2 Discover verified candidates"]
    A2 --> A3["A3 Apply deterministic filters"]
    A3 -->|excluded| X["Exclusion record<br/>reason + citation"]
    A3 -->|included| A4["A4 Rank + explain"]
    A4 --> A5["A5 Compare selected schemes"]
    A4 --> A6["A6 Assess convergence"]
    A4 --> A7["A7 Generate draft roadmap"]
    A5 --> O["Planning result"]
    A6 --> O
    A7 --> O
    X --> O
```

### 2.3 Planning request contract (design)

```python
class PlanningRequest(BaseModel):
    project_id: UUID
    assessment_date: date
    objective_text: str | None = None
    candidate_limit: int = Field(default=20, ge=1, le=100)
    selected_scheme_version_ids: list[UUID] = []
    include_provisional: bool = False  # only for labelled exploration; cannot score as verified
```

```python
class PlanningResult(BaseModel):
    run_id: UUID
    status: Literal["completed", "needs_review", "failed"]
    recommendations: list[Recommendation]
    exclusions: list[Exclusion]
    comparison: Comparison | None
    convergence: list[ConvergenceAssessment]
    roadmap: Roadmap | None
    limitations: list[Limitation]
    citations: list[Citation]
    model_metadata: ModelMetadata | None
```

### 2.4 Candidate contract

```python
class Recommendation(BaseModel):
    scheme_version_id: UUID
    scheme_name: str
    relevance_score: Decimal
    score_breakdown: list[ScoreComponent]   # criterion, points, evidence
    eligibility_overview: EligibilityOverview
    funding_summary: FundingSummary
    verification_status: VerificationStatus
    effective_from: date
    effective_to: date | None
    citations: list[Citation]
    explanation: str | None               # LLM prose, never a status
```

A score is a relevance aid. It must be labelled "relevance" in every schema, UI
label, and export. No field named `eligible` may be derived from it.

### 2.5 Discovery and filter rules

1. Filter to `verification_status = verified` and effective on the assessment
   date; provisional data is excluded from scored results.
2. Filter by scheme level, geography, activity permission/prohibition, and
   mandatory criteria whose inputs are known.
3. Record excluded candidates with a stable reason code and a human-readable
   reason. Do not silently discard.
4. Use vector retrieval only to find evidence and candidate passages; vector
   similarity is never the eligibility decision.
5. If no candidate survives, return `insufficient_evidence` with the filters
   and queries attempted.

### 2.6 Convergence semantics

Convergence is a database fact, not an LLM judgement:

| Lookup result | Output |
|---|---|
| No explicit rule for the pair | `insufficient_evidence` + review item |
| Rule `permitted`, conditions met | `permitted` + conditions + clause |
| Rule `permitted`, conditions unmet | `restricted` + unmet condition + clause |
| Rule `prohibited` | `prohibited` + clause; state that double funding is barred |
| Conflicting rules | `insufficient_evidence` until a human resolves |

A roadmap that assumes convergence must reference an assessment that is not
`prohibited`; otherwise the stage is marked blocked.

### 2.7 Roadmap semantics

Stages come from `scheme_timeline_stages`, required documents, and approvals in
the verified catalogue. Each stage carries:

- order and dependency;
- authority/approval;
- required document/evidence;
- source citation;
- gap flag when official data is missing.

The roadmap is a **draft**, not a schedule commitment or sanction.

## 3. Engine B — Eligibility and Compliance

### 3.1 Components

| Component | Input | Output | Deterministic? |
|---|---|---|---|
| B1 DPR Processor | Uploaded PDF/images | Page text, method, checksum, failure state | Yes |
| B2 Information Extraction | Page text | Candidate facts with page, confidence, method | Hybrid; LLM extracts only, never decides |
| B3 Fact Verification | Candidate facts + officer review | Usable inputs with status/confidence | Yes rules |
| B4 Guideline Retrieval | Scheme version, rule set, queries | Clause/page evidence + sufficiency | Ranked retrieval with hard metadata filters |
| B5 Eligibility Rule Evaluator | Rule set + resolved inputs | One outcome per rule | **Yes** |
| B6 Financial Compliance Validator | Financial rules + decimal inputs | Financial pass/fail/pending + calculations | **Yes** |
| B7 Document Compliance Checker | Required documents + evidence gate | Document checks + missing items | **Yes** |
| B8 Missing Requirement Detector | Outcomes + catalogue requirements | Typed missing items + corrective actions | **Yes** |
| B9 Compliance Report Generator | Fixed outcomes + citations + review | Immutable report snapshot | **Yes** assembly; LLM prose only |

### 3.2 Internal flow

```mermaid
flowchart LR
    D["DPR + supporting documents"] --> B1["B1 Extract pages"]
    B1 --> B2["B2 Extract candidate facts"]
    B2 --> B3["B3 Officer-confirmed inputs"]
    C["Verified rule set"] --> B4["B4 Retrieve clause evidence"]
    B3 --> B5["B5 Evaluate rules"]
    B4 --> B5
    B5 --> B6["B6 Financial checks"]
    B5 --> B7["B7 Document/evidence checks"]
    B6 --> B8["B8 Missing requirements"]
    B7 --> B8
    B5 --> B9["B9 Compose report"]
    B8 --> B9
    B9 --> O["PASS / FAIL / PENDING<br/>+ citations + actions"]
```

### 3.3 Compliance request contract (design)

```python
class ComplianceRequest(BaseModel):
    project_id: UUID
    scheme_version_id: UUID
    assessment_date: date
    document_ids: list[UUID]
    rule_set_id: UUID | None = None  # explicit selection; never inferred from "latest"
```

```python
class RuleOutcome(BaseModel):
    rule_id: UUID
    rule_code: str
    category: RuleCategory
    severity: Literal["blocking", "advisory"]
    status: Literal["PASS", "FAIL", "PENDING"]
    reason_code: str
    reason: str
    inputs_used: dict[str, Any]
    citation: Citation | None
    missing_items: list[MissingItem]
```

### 3.4 Deterministic evaluation contract

The evaluator:

- runs offline, with no network, database, clock, or randomness;
- reads only declared `required_inputs`;
- uses three-valued logic (`TRUE`, `FALSE`, `UNKNOWN`);
- returns exactly one outcome per rule;
- raises `InvalidRuleError` for a malformed rule rather than returning a soft
  result;
- records the compared values in `inputs_used`;
- is the only writer of `check_results.status`.

Input resolution order:

1. Officer-entered project field.
2. Extracted fact with status `confirmed` or `corrected`.
3. Extracted fact with status `extracted` **and** confidence ≥ 0.85, flagged as
   unconfirmed.
4. Otherwise `UNKNOWN` → `PENDING`.

Evidence gate: a logical `TRUE` whose expected evidence is absent becomes
`PENDING`, naming the missing evidence. This prevents "no document uploaded"
from producing a pass.

### 3.5 Status classification

| Condition | Status |
|---|---|
| Rule true, all required inputs confirmed, evidence present | `PASS` |
| Rule false with confirmed inputs | `FAIL` |
| Input missing, unconfirmed, below confidence threshold | `PENDING` |
| Required document/approval absent | `PENDING` + missing item |
| Rule set missing or conflicting | Run `needs_review`; no fabricated checks |
| Malformed rule | Run `failed`/`needs_review`; never `PENDING` |

### 3.6 Financial validation

- Money uses `numeric(14,2)` or `Decimal`; floating point is forbidden.
- Percentages are bounded 0–100 and compared against verified funding
  conditions.
- The validator records the exact compared values and the clause.
- A missing amount is `PENDING`, not zero.
- No currency conversion is performed unless an approved, sourced rule requires
  it.

### 3.7 Missing requirement detection

Each missing item is typed:

| Type | Examples | Corrective action |
|---|---|---|
| `document` | DPR, estimate, approval letter | Upload the named document |
| `approval` | Panchayat resolution, technical sanction | Obtain and upload the approval |
| `financial` | Budget head, matching share, cost breakdown | Provide the financial input |
| `evidence` | Photograph, certificate, site proof | Provide the evidence required by the clause |
| `data` | Missing project field or fact | Enter or confirm the value |

A missing item carries a blocking flag when it prevents a `PASS` for a
`blocking` rule.

### 3.8 LLM boundary

| Allowed | Forbidden |
|---|---|
| Extract candidate facts with page references | Set or change a rule status |
| Summarise fixed outcomes | Invent a rule, amount, deadline, or clause |
| Draft corrective-action prose from a missing item | Declare eligibility or approval |
| Answer "where is this stated?" with a citation | Resolve conflicting guideline versions |

The explanation prompt receives resolved statuses as immutable context. A
post-generation consistency check drops any prose that contradicts a status and
logs `llm.inconsistent_explanation`; the status is untouched.

## 4. Shared kernel contracts

| Service | Interface | Consumers |
|---|---|---|
| Catalogue | `get_effective_versions`, `get_rule_set`, `get_convergence_rule` | A2, A3, A6, B4, B5 |
| Evidence | `retrieve(query, filters) -> EvidenceResult` | A2, A4, B4 |
| Facts | `resolve_inputs(project_id, keys) -> ResolvedInputs` | A1, B3, B5 |
| Audit | `record(event) -> None` | Both |
| AI | `extract_facts`, `explain_resolved_result` | A1, A4, B2, B9 |

The shared kernel contains no engine-specific ranking or rule logic.

## 5. Persistence map

| Engine output | Table(s) |
|---|---|
| Planning run and inputs | `planning_runs` |
| Recommendations and citations | `recommendations`, `recommendation_citations` |
| Comparison | `comparisons`, `comparison_items` |
| Convergence | `convergence_assessments` |
| Roadmap | `roadmaps`, `roadmap_stages` |
| Documents and pages | `project_documents`, `document_pages` |
| Extracted facts | `extracted_facts` |
| Compliance run | `assessment_runs` |
| Rule outcomes | `check_results` |
| Missing items | `assessment_missing_items` |
| Officer review | `officer_reviews` |
| Report snapshot | `reports` |
| Audit | `audit_events` |

## 6. Failure semantics

| Failure | Engine A | Engine B |
|---|---|---|
| LLM unavailable | Keep deterministic candidates; mark explanations unavailable | Keep deterministic statuses; mark explanations unavailable |
| Retrieval empty | `insufficient_evidence` with queries | `INSUFFICIENT_EVIDENCE`; do not guess |
| Conflicting verified versions | `needs_review` | `needs_review` |
| Malformed rule | n/a | `failed`/`needs_review`; no partial result |
| Database write failure | Transaction rollback; run `failed` | Transaction rollback; run `failed` |
| Out-of-scope project | `403`/not found; no run created | `403`/not found; no run created |

## 7. Test obligations

| Test | Engine |
|---|---|
| Deterministic filters exclude a known-ineligible candidate with reason | A |
| Score breakdown sums to the displayed score | A |
| Recommendation citation resolves to document/version/page | A |
| No convergence rule → `insufficient_evidence` | A |
| Prohibited convergence never appears in a roadmap as approved | A |
| Rule evaluator 100-run determinism | B |
| Known PASS, FAIL, and PENDING fixtures per rule | B |
| Missing evidence downgrades a logical PASS | B |
| Low-confidence fact produces `PENDING` until confirmed | B |
| Malformed rule raises, never soft-passes | B |
| Injected document instruction changes no status | B |
| Contradicting LLM explanation is discarded | B |
| Report snapshot is immutable | B |

These tests are part of the Phase 4 acceptance gate. They are implemented in
`ai/tests/` and `backend/tests/test_15_api_engines.py` /
`test_16_api_intelligence.py` against synthetic fixtures; live-provider,
Tesseract and production vector-store verification remain pending (see
[`phase-4-ai-engines.md`](phase-4-ai-engines.md)). Until those external
dependencies are provisioned and verified, the engines must not be described as
production-ready.
