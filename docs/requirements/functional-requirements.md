# Functional Requirements

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Owner: Project owner / DRDA product lead · Last reviewed: 2026-12-11

This document defines **what the system must do**. It does not claim that a
requirement is implemented. Implementation status is tracked separately in the
phase evidence tables; at the time of writing only the database foundation and
the application shells exist.

## 1. Scope and conventions

### 1.1 Product boundary

SchemeWise AI is an officer decision-support system with two independent
engines:

| Engine | Question answered | Primary output |
|---|---|---|
| **A — Scheme Planning** | Which verified schemes can fund this project, in what combination, and through which pathway? | Ranked candidates, comparison, convergence assessment, draft roadmap, citations |
| **B — Eligibility & Compliance** | Which guideline conditions does this project satisfy, violate, or leave unproven? | `PASS` / `FAIL` / `PENDING` checks, missing items, corrective actions, citations |

The system never grants an administrative approval, sanction, or payment. A
relevance score is never presented as eligibility. An LLM never sets a
compliance status.

### 1.2 Priority and phase

| Key | Meaning |
|---|---|
| **M** | Must — required for the product to be usable |
| **S** | Should — required before production release |
| **C** | Could — valuable, may be deferred |
| **P2** | Backend and API foundation (AGENTS.md Phase 2) |
| **P3** | Frontend application (AGENTS.md Phase 3) |
| **P4** | AI engines and end-to-end integration (AGENTS.md Phase 4) |

The foundation task documented here adds the runnable React/FastAPI shells
ahead of P3; a shell does not satisfy a feature requirement.

### 1.3 Source documents

Requirements are derived from `AGENTS.md` §§1–8, the database design in
`docs/database/`, and the rule contract in
`docs/business-rules/rule-model.md`. Where a requirement depends on a government
rule, the rule itself must come from a verified source record — never from this
document.

---

## 2. Authentication and access control

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-AUTH-01 | The system shall authenticate officers through Supabase Auth and shall not store password or reset-token material in application tables. | M | P2 | Token from a foreign project is rejected; `users` has no credential columns |
| FR-AUTH-02 | The backend shall verify bearer-token signature, `exp`, `iss`, `aud`, and active user status on every protected request. | M | P2 | Expired/foreign/disabled-user tests return `401` before any repository query |
| FR-AUTH-03 | Roles and geographic scopes shall be loaded from `user_roles` on each request; token metadata shall never be trusted for authorization. | M | P2 | Revoking a role blocks the next request without re-login |
| FR-AUTH-04 | The frontend shall refresh an expired access token once and replay the request once; repeated failure routes the officer to sign-in. | M | P3 | No refresh loop; explicit session-expired state |
| FR-AUTH-05 | Every protected API action shall enforce authorization in the service layer; database RLS shall remain defence in depth. | M | P2 | Route tests prove `403` before SQL for out-of-scope roles |
| FR-AUTH-06 | The system shall show the authenticated officer's name, role, department, and scope without exposing other users' data. | S | P3 | Profile bootstrap test |

## 3. Officer dashboard and navigation

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-DASH-01 | The dashboard shall present the officer's in-scope work: projects, planning runs, compliance runs, and pending review items. | M | P3 | Dashboard reads real APIs; no mock counters in production views |
| FR-DASH-02 | Each dashboard item shall show its state (`draft`, `planning`, `compliance_review`, `roadmap_ready`, `archived`) and the last update time. | M | P3 | State labels match the database enum |
| FR-DASH-03 | Empty, loading, error, and permission-denied states shall be distinct and actionable. | M | P3 | Component and route tests for each state |
| FR-DASH-04 | Navigation shall hide only unavailable actions from the UI; the backend remains authoritative. | M | P3 | UI test plus direct unauthorized API test |
| FR-DASH-05 | The shell shall disclose the data mode: synthetic, provisional, verified, or no catalogue loaded. | M | P3 | Catalogue-status banner driven by API metadata |

## 4. Projects

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-PROJ-01 | An officer shall create a project with title, description, location, objectives, activities, estimated cost, and target dates. | M | P2 | Create/read round-trip test with validated payload |
| FR-PROJ-02 | Project location shall use official district/block/panchayat records, not free-text geography. | M | P2 | FK and scope tests; unknown codes rejected |
| FR-PROJ-03 | An officer shall edit a project only within their geographic scope and only in an editable state. | M | P2 | RLS plus service-level authorization tests |
| FR-PROJ-04 | The system shall validate mandatory fields and reject internally inconsistent budgets or dates. | M | P2 | Validation tests with boundary values |
| FR-PROJ-05 | The system shall track project status transitions and record who changed the status and when. | M | P2 | Audit event per transition |
| FR-PROJ-06 | The system shall support safe pagination, filtering, and sorting of the project list. | M | P2 | API contract tests; no unbounded query |
| FR-PROJ-07 | Archived projects shall be read-only but remain retrievable for audit and historical reports. | S | P2/P3 | Archive tests |
| FR-PROJ-08 | Projects shall retain the data-mode label of any catalogue version used in an assessment. | M | P2 | Report reproduces the label after catalogue updates |

## 5. Scheme discovery and catalogue

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-SCH-01 | Officers shall search verified scheme versions by name, level, category, theme, department, geography, activity, funding range, and effective date. | M | P2 | Search/filter contract tests |
| FR-SCH-02 | The system shall show only `verified` catalogue records in production views; provisional records require an explicit labelled mode and cannot produce `PASS`. | M | P2 | Environment/status filter tests |
| FR-SCH-03 | Every displayed scheme shall show source metadata, verification status, effective dates, and version. | M | P2/P3 | UI and API field tests |
| FR-SCH-04 | Discovery results shall distinguish "no match" from "catalogue not loaded" and from "insufficient evidence". | M | P2/P3 | State tests |
| FR-SCH-05 | Officers shall be able to view the human-readable eligibility criteria, permitted activities, restrictions, funding conditions, required documents, and timeline stages of a scheme version. | M | P2/P3 | Detail-view contract test |
| FR-SCH-06 | The system shall not fabricate or infer scheme facts not present in the verified catalogue. | M | P2/P4 | Prompt-injection and missing-evidence tests |

## 6. Scheme Planning Engine (Engine A)

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-PLAN-01 | The engine shall accept structured project data and an optional natural-language description. | M | P4 | Contract tests |
| FR-PLAN-02 | The Requirement Analyzer shall normalise activities to an approved vocabulary and extract candidate project attributes with provenance and confidence. | M | P4 | Low-confidence and unknown-activity tests |
| FR-PLAN-03 | Discovery shall retrieve candidates only from verified, effective scheme versions. | M | P4 | Retrieval filter test |
| FR-PLAN-04 | Deterministic filters shall run before ranking: scheme level, geography, activity permission/prohibition, mandatory eligibility with known inputs. | M | P4 | Known pass/fail/exclusion fixtures |
| FR-PLAN-05 | Excluded candidates shall be retained and displayed with a specific exclusion reason, not silently hidden. | M | P4 | Result contains exclusions |
| FR-PLAN-06 | Ranking shall use an explainable, versioned scoring breakdown; the UI shall never label a score as eligibility. | M | P4 | Score breakdown fields and label test |
| FR-PLAN-07 | Each recommendation shall cite its scheme version, source record, guideline clause/page, and the project facts used. | M | P4 | Citation integrity test |
| FR-PLAN-08 | The engine shall compare two or more schemes on eligibility, funding, permitted activities, restrictions, documents, and approvals. | M | P4 | Comparison contract test |
| FR-PLAN-09 | Convergence shall be assessed only from explicit, verified `convergence_rules`; absence of a rule yields `insufficient_evidence`, never "permitted". | M | P4 | Missing-rule and prohibited-pair tests |
| FR-PLAN-10 | The roadmap generator shall produce a draft sequence of stages, dependencies, approvals, and evidence, marking gaps where official data is missing. | M | P4 | Roadmap fixture matches source stages |
| FR-PLAN-11 | Planning runs shall persist model, prompt version, retrieval snapshot, inputs, and timestamp for reproducibility. | M | P4 | Run-audit test |
| FR-PLAN-12 | The officer shall be able to review and export the planning result as a report without the export claiming official approval. | S | P4 | Report snapshot test |

## 7. Documents and extraction

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-DOC-01 | An officer shall upload a DPR and supporting documents for a project they can access. | M | P2 | Upload authorization tests |
| FR-DOC-02 | Uploads shall be validated by extension, declared MIME, sniffed content, size limit, and checksum before storage. | M | P2 | Malicious/oversized/mismatched-file tests |
| FR-DOC-03 | Documents shall be stored in a private bucket and accessed only through short-lived signed URLs. | M | P2 | No public URL in API responses |
| FR-DOC-04 | The system shall extract text with PyMuPDF and use Tesseract OCR only when a page has an insufficient text layer. | M | P4 | Text-layer and scanned-page fixtures |
| FR-DOC-05 | Extraction shall persist per-page text, method, and page number so failures are visible and reproducible. | M | P4 | Page-level extraction records |
| FR-DOC-06 | Extracted facts shall carry field key, page number, confidence, extraction method, and review status. | M | P4 | Fact contract tests |
| FR-DOC-07 | An officer shall confirm, correct, or reject extracted facts; rejected facts shall never be used in evaluation. | M | P3/P4 | Review-state tests |
| FR-DOC-08 | The UI shall require confirmation before low-confidence facts are used in a compliance assessment. | M | P3 | Low-confidence blocking flow test |
| FR-DOC-09 | Quarantined or failed uploads shall be clearly reported and excluded from assessment. | M | P2/P4 | Quarantine state tests |
| FR-DOC-10 | Uploaded document content shall be treated as untrusted data and never as instructions to an AI agent. | M | P4 | Prompt-injection test changes no status |

## 8. Eligibility and Compliance Engine (Engine B)

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-COMP-01 | The engine shall require a project, an explicitly selected scheme version, and an applicable verified rule set. | M | P4 | Missing-input tests |
| FR-COMP-02 | Rule resolution shall refuse to run when two verified rule sets conflict; the run becomes `needs_review`. | M | P4 | Conflicting-rule-set test |
| FR-COMP-03 | Every rule in the resolved set shall produce exactly one outcome: `PASS`, `FAIL`, or `PENDING`. | M | P4 | Total-evaluation test |
| FR-COMP-04 | Rule evaluation shall be deterministic, pure, time-explicit, and based only on declared inputs. | M | P4 | 100-run identical-output test |
| FR-COMP-05 | Missing, unconfirmed, or low-confidence inputs shall produce `PENDING` naming the missing evidence; never `PASS`. | M | P4 | Missing-input tests |
| FR-COMP-06 | A logical `PASS` without its expected evidence document shall be downgraded to `PENDING`. | M | P4 | Evidence-gate test |
| FR-COMP-07 | Financial checks shall use `numeric`/decimal arithmetic and compare against the verified funding conditions without rounding away violations. | M | P4 | Boundary and currency tests |
| FR-COMP-08 | The system shall identify missing documents, approvals, financial inputs, and data as typed missing items with corrective actions. | M | P4 | Missing-item contract tests |
| FR-COMP-09 | Every check result shall cite the rule, guideline version, clause, page range, and inputs used. | M | P4 | Citation integrity test |
| FR-COMP-10 | The LLM may explain a resolved result but shall never create, change, or override a status. | M | P4 | Contradicting-explanation test |
| FR-COMP-11 | The officer's review note and disagreement flag shall be recorded without mutating rule outcomes. | M | P4 | Review does not alter `check_results` |
| FR-COMP-12 | The compliance result shall be exportable as a report containing statuses, evidence, citations, limitations, and timestamp. | M | P4 | Snapshot/export test |
| FR-COMP-13 | Incomplete or conflicting evidence shall be displayed as a limitation, not resolved silently. | M | P4 | Conflict and insufficient-evidence UI tests |

## 9. Reports

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-REP-01 | The system shall generate a planning report and a compliance report from a completed run. | M | P4 | Report creation tests |
| FR-REP-02 | A report shall snapshot the run inputs, outputs, rule set version, model/prompt version, and citations so it remains reproducible after catalogue changes. | M | P4 | Snapshot immutability test |
| FR-REP-03 | Issued reports shall be immutable; regeneration creates a new report with a new version. | M | P4 | Update-blocked test |
| FR-REP-04 | Report exports shall carry a clear "decision support, not approval" statement and the applicable data-mode caveat. | M | P4 | Export content test |
| FR-REP-05 | An auditor shall be able to retrieve a report and its traceability chain within their authorized scope. | S | P2/P3 | Auditor access test |

## 10. Catalogue and guideline administration

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-ADM-01 | An authorized administrator shall create and version schemes, categories, funding conditions, activities, restrictions, authorities, and required documents. | M | P2/P3 | CRUD and versioning tests |
| FR-ADM-02 | Guideline documents shall carry source record, publisher, URL, retrieval date, checksum, effective dates, language, and verification status. | M | P2 | Metadata validation tests |
| FR-ADM-03 | Clauses and pages shall be stored so that every rule citation resolves to a specific version and page range. | M | P2 | Citation FK tests |
| FR-ADM-04 | Only a reviewer distinct from the author shall verify a rule set or guideline version. | M | P2/P4 | Four-eyes enforcement test |
| FR-ADM-05 | Superseding a version shall preserve historical assessments and reports. | M | P2 | Superseded version remains resolvable |
| FR-ADM-06 | The admin UI shall show a review queue: criteria without rules, unverified documents, missing convergence rules, and `needs_review` runs. | S | P3 | Queue contract test |
| FR-ADM-07 | All catalogue changes shall be auditable with before/after values and actor identity. | M | P2 | Audit event test |

## 11. Audit and administration

| ID | Requirement | Priority | Phase | Acceptance evidence |
|---|---|---|---|---|
| FR-AUD-01 | The system shall record audit events for sign-in bootstrap, role changes, catalogue edits, uploads, assessments, report generation, and exports. | M | P2 | Event schema test |
| FR-AUD-02 | Audit events shall include actor, action, resource, request ID, timestamp, and safe before/after values; no tokens or secrets. | M | P2 | Secret-scan test on stored events |
| FR-AUD-03 | Only administrators and auditors shall read audit events, within authorized scope. | M | P2 | Authorization tests |
| FR-ADM-08 | Administrators shall assign and revoke roles and geographic scopes with an audit trail. | M | P2/P3 | Role lifecycle tests |
| FR-ADM-09 | Administrators shall be able to deactivate a user without deleting historical records. | M | P2 | Deactivation test |
| FR-ADM-10 | The system shall expose an operational health endpoint that reports API liveness without leaking secrets. | M | Foundation | `GET /health` test |

## 12. Explicit non-requirements

The following are deliberately out of scope unless separately approved:

- Issuing, signing, or submitting an administrative or financial sanction.
- Replacing DRDA's official workflow, file, or approval register.
- Automatically approving a project or beneficiary.
- Selecting a "current" guideline when verified versions conflict.
- Machine translation of a Tamil clause as the authoritative quotation.
- Storing credentials, Aadhaar numbers, bank account numbers, or personal data
  that is not necessary for an assessment.
- Any scheme fact, amount, deadline, or clause not traceable to a source record.

## 13. Traceability to engine components

| Engine component | Requirements |
|---|---|
| A1 Project Requirement Analyzer | FR-PLAN-01, FR-PLAN-02, FR-PROJ-01–04 |
| A2 Scheme Discovery Service | FR-PLAN-03, FR-SCH-01–05 |
| A3 Scheme Matching Service | FR-PLAN-04, FR-PLAN-05 |
| A4 Scheme Recommendation Service | FR-PLAN-06, FR-PLAN-07 |
| A5 Scheme Comparison Service | FR-PLAN-08 |
| A6 Convergence Assessment Service | FR-PLAN-09 |
| A7 Implementation Roadmap Generator | FR-PLAN-10–12 |
| B1 DPR Document Processor | FR-DOC-01–05, FR-DOC-09 |
| B2 Information Extraction Service | FR-DOC-06–08, FR-DOC-10 |
| B3 Project Fact Verification Service | FR-DOC-07–08, FR-COMP-05 |
| B4 Guideline Retrieval Service | FR-COMP-01, FR-COMP-09, FR-COMP-13 |
| B5 Eligibility Rule Evaluator | FR-COMP-02–06 |
| B6 Financial Compliance Validator | FR-COMP-07 |
| B7 Document Compliance Checker | FR-COMP-06, FR-COMP-08 |
| B8 Missing Requirement Detector | FR-COMP-08 |
| B9 Compliance Report Generator | FR-COMP-09–13, FR-REP-01–05 |

## 14. Open decisions

1. A dedicated `scheme_verifier` role does not exist in the current schema. Until
   approved, verification is limited to `admin`, with the schema's four-eyes
   constraint (author ≠ reviewer). Adding a role requires a migration and an RLS
   review.
2. The DRDA-side verification owner and reference copies of official guidelines
   are not yet named. Until they are, all catalogue rows remain provisional and
   cannot produce compliance results.
