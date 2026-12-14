# ER Model and Traceability Invariants

Status: Proposed · Phase: 1 · Companion: [`schema.md`](schema.md)

## 1. The one chain that must never break

Every compliance result and every recommendation must be reconstructible from
stored data alone:

```
source_records                  official provenance (publisher, URL, GO number, checksum)
   └─ guideline_documents       a specific version, with effective dates + verification_status
        └─ guideline_clauses    clause number, heading, page range
             └─ document_chunks chunk of clause text + vector reference
                  └─ rules      rule_code, required_inputs, safe expression, clause_ref

projects → project_documents → document_pages → extracted_facts
   └─ assessment_runs           project + scheme_version + rule_set + model + prompt_version
        └─ check_results        rule + PASS|FAIL|PENDING + inputs_used + clause_ref + evidence
             └─ reports         immutable snapshot of a completed run
```

If an output cannot be walked back through that chain, it is not displayable.

## 2. ER diagram (core entities)

```mermaid
erDiagram
    DEPARTMENTS ||--o{ DEPARTMENTS : parent_of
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
    SCHEME_VERSIONS ||--o{ SCHEME_TIMELINE_STAGES : sequences
    SCHEME_VERSIONS }o--o{ AUTHORITIES : administered_by
    SCHEME_VERSIONS ||--o{ CONVERGENCE_RULES : pairs_with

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
    PROJECT_DOCUMENTS ||--o{ EXTRACTED_FACTS : sources

    PROJECTS ||--o{ PLANNING_RUNS : planned_by
    PLANNING_RUNS ||--o{ RECOMMENDATIONS : ranks
    RECOMMENDATIONS ||--o{ RECOMMENDATION_CITATIONS : evidenced_by
    PROJECTS ||--o{ COMPARISONS : compares
    COMPARISONS ||--o{ COMPARISON_ITEMS : includes
    PROJECTS ||--o{ CONVERGENCE_ASSESSMENTS : assessed_for
    PROJECTS ||--o{ ROADMAPS : roadmap_for
    ROADMAPS ||--o{ ROADMAP_STAGES : stages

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

    PROJECTS ||--o{ PROCESSING_JOBS : tracks
    PROJECT_DOCUMENTS ||--o{ PROCESSING_JOBS : tracks
    GUIDELINE_DOCUMENTS ||--o{ PROCESSING_JOBS : tracks
```

## 3. Invariants

These are the rules the schema must be able to enforce. Each becomes a
constraint or a database test in Phase 1.

| # | Invariant | Enforcement |
|---|---|---|
| I1 | A `check_results` row cannot exist without an `assessment_run` and a `rule` | FK, `NOT NULL` |
| I2 | A `rule` without `clause_ref` (or an explicitly recorded `authority_note_id`) cannot be published | `CHECK (clause_id IS NOT NULL) WHERE verification_status='verified'` |
| I3 | A scheme version cannot have two `verified` rule sets with overlapping effective ranges | exclusion constraint on `daterange` |
| I4 | A scheme version cannot be `superseded` while it is the target of a `completed` assessment run that produced a `reports` row | trigger / service guard; report keeps the old version id |
| I5 | `supersedes_version_id` must point to the same `scheme_id` and to an earlier `version_no` | trigger |
| I6 | `convergence_rules` is unordered: `(a,b)` and `(b,a)` cannot both exist | `CHECK (scheme_version_a_id < scheme_version_b_id)` + unique |
| I7 | `check_results.status='PASS'` requires `inputs_used` to contain every key in `rules.required_inputs` | evaluator contract + test |
| I8 | `extracted_facts.confidence < threshold` cannot be used in evaluation unless `status='confirmed'` | evaluator contract + test |
| I9 | `document_chunks.vector_id` is unique, and deleting a chunk deletes its vector (rebuildable) | unique index + rebuild script |
| I10 | `reports.content_snapshot` is immutable after `status='issued'` | `BEFORE UPDATE` trigger raising |
| I11 | Effective range always satisfies `effective_from < effective_to` (or `effective_to IS NULL`) | `CHECK` |
| I12 | A user's scope (`district`/`block`/`panchayat`) must match the project's location for write access | RLS policy |
| I13 | A `processing_jobs` row must be anchored to a project, project document, or guideline document | `CHECK (processing_jobs_anchor_required)` + anchor-following RLS |

## 4. Why these entities are separate

- **`schemes` vs `scheme_versions`** — guidelines change; a versioned row is
  what a rule and an assessment point at. Merging them makes historical
  reproducibility impossible.
- **`source_records` vs `guideline_documents`** — a G.O. can publish a document;
  the document can be re-issued. Provenance (URL, checksum, retrieval date)
  belongs to the source, effective dates belong to the document.
- **`guideline_clauses` vs `document_chunks`** — clauses are the citation unit
  an officer quotes; chunks are a retrieval artefact that may change when the
  chunking strategy changes without invalidating the citation.
- **`rules` vs `eligibility_criteria`** — criteria are what the guideline says
  in human terms; rules are the machine-evaluable form. Some criteria have no
  automatable rule yet, and that gap must be visible rather than invented.
- **`check_results` vs `officer_reviews`** — an officer disagreement is evidence
  for the deciding authority, not a mutation of the engine's output.
