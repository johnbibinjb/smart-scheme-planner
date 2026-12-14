# Non-Functional Requirements

Status: Approved design baseline · Applies to: SchemeWise AI (KKH-26)
Last reviewed: 2026-12-11

These requirements define the quality attributes the system must meet. Targets
are engineering commitments for the pilot unless marked "to be confirmed".
They do not imply that the capability is already implemented.

## 1. Security

Target baseline: **OWASP ASVS 4.0 Level 2** for exposed application surfaces,
with Level 3 controls for authentication administration and audit access where
practical.

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-SEC-01 | All transport shall use HTTPS/TLS 1.2+; HTTP shall redirect or be rejected in production. | Deployment check; HSTS enabled at the edge |
| NFR-SEC-02 | The backend shall verify every bearer token's signature, issuer, audience, expiry, and active user status. | Negative tests for each claim |
| NFR-SEC-03 | Authorization shall be enforced in the service layer, with RLS as defence in depth. | Route/service tests plus RLS suite |
| NFR-SEC-04 | Runtime database access shall use a non-owner role without `BYPASSRLS`; service-role credentials shall never be used in a request path. | Role inspection; grep gate |
| NFR-SEC-05 | CORS shall allow only explicitly configured origins; wildcard origins with credentials are forbidden. | Configuration test |
| NFR-SEC-06 | Secrets shall live only in environment/secret stores; no secret shall be committed, logged, returned by an API, or exposed in a `VITE_*` variable. | Secret scan in CI; bundle grep |
| NFR-SEC-07 | Uploads shall be validated by extension, declared MIME, sniffed content, size, and checksum; filenames shall never be trusted as paths. | Malicious fixture tests |
| NFR-SEC-08 | Uploaded files shall be private; access shall use signed URLs with a TTL of 15 minutes or less. | Bucket policy + API test |
| NFR-SEC-09 | Authentication and expensive endpoints shall be rate limited. | 429 behaviour test |
| NFR-SEC-10 | Security headers shall be set (CSP, `X-Content-Type-Options`, `Referrer-Policy`, frame restrictions). | Header test |
| NFR-SEC-11 | Admin and verifier actions shall require MFA when the identity provider supports it. | Configuration evidence; to be confirmed for pilot |
| NFR-SEC-12 | Dependencies shall be pinned to compatible ranges and scanned for known vulnerabilities before release. | `npm audit`, `pip-audit`, CI report |
| NFR-SEC-13 | Error responses shall not disclose stack traces, SQL, file paths, or secrets. | Error-contract tests |
| NFR-SEC-14 | The application shall fail closed when identity, role, or authorization context is missing. | Missing-identity tests return zero rows / `401` |

## 2. Privacy and data protection

The system is designed to support compliance with applicable Indian law,
including the Digital Personal Data Protection Act, 2023. Legal applicability,
notice wording, and retention periods require confirmation by the data owner;
this document is not legal advice.

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-PRV-01 | Collect only data necessary for scheme planning, compliance assessment, and audit. | Data inventory review |
| NFR-PRV-02 | Do not store Aadhaar, bank account, caste, health, or other sensitive identifiers unless a verified scheme rule requires them and the data owner approves. | Schema review; field-level classification |
| NFR-PRV-03 | Personal data shall be classified and access-controlled by role and geographic scope. | RLS matrix tests |
| NFR-PRV-04 | Logs shall exclude document contents, tokens, full personal identifiers, and secrets. | Log-redaction tests |
| NFR-PRV-05 | Documents shall remain private and be retrievable only by authorized officers within scope. | Signed-URL and RLS tests |
| NFR-PRV-06 | Retention and deletion schedules shall be configurable and approved before production; audit records shall not be deleted before their approved retention period. | Retention policy + job tests |
| NFR-PRV-07 | Data residency and Supabase region shall be confirmed by the data owner before production. | Deployment decision record |
| NFR-PRV-08 | Reports and exports shall include only the minimum evidence required and shall be access-controlled. | Report authorization tests |

## 3. Reliability and availability

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-REL-01 | The API shall expose a liveness endpoint that does not depend on the database. | `GET /health` test |
| NFR-REL-02 | Readiness shall verify required dependencies and return a non-200 state when they are unavailable. | Readiness test (Phase 2) |
| NFR-REL-03 | A compliance run shall never return a partial result as complete; failures shall be `failed` or `needs_review`. | Run-state transition tests |
| NFR-REL-04 | Missing evidence shall yield `PENDING`, never a default `PASS`. | Rule and API tests |
| NFR-REL-05 | Database writes for a run and its results shall be transactional. | Rollback test |
| NFR-REL-06 | Upload and assessment operations shall be idempotent using client request keys or content checksums. | Duplicate-submit tests |
| NFR-REL-07 | Pilot availability target: 99.5% monthly, excluding announced maintenance. | Monitoring report |
| NFR-REL-08 | Recovery targets for the pilot: RPO ≤ 24 hours, RTO ≤ 8 hours. Production targets require approval. | Restore drill evidence |
| NFR-REL-09 | External AI failures shall degrade to a labelled explanation-unavailable state, not alter deterministic results. | Fault-injection test |
| NFR-REL-10 | Retries against external services shall be bounded and shall not duplicate writes. | Retry policy test |

## 4. Performance

Targets are measured server-side at the 95th percentile unless stated otherwise,
on the pilot deployment with a warm database.

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-PERF-01 | CRUD and list API responses | ≤ 400 ms |
| NFR-PERF-02 | Scheme catalogue search/filter | ≤ 700 ms for 10,000 scheme versions |
| NFR-PERF-03 | Deterministic compliance evaluation | ≤ 5 s for 200 rules, excluding document extraction and LLM explanation |
| NFR-PERF-04 | PDF text extraction | ≤ 60 s for a 100-page text-layer PDF |
| NFR-PERF-05 | OCR processing | Asynchronous; progress visible; no request held open beyond 30 s |
| NFR-PERF-06 | LLM explanation generation | Asynchronous; timeout ≤ 30 s per batch; failure does not block status display |
| NFR-PERF-07 | Frontend LCP on a mid-range mobile device | ≤ 2.5 s on the pilot network profile |
| NFR-PERF-08 | Initial JavaScript bundle | ≤ 300 KB gzipped for the authenticated shell; route-level code splitting required |
| NFR-PERF-09 | 25 MB upload on a 10 Mbps connection | Completes or reports progress within 60 s |
| NFR-PERF-10 | Database queries | No unbounded list query; pagination required on all collection endpoints |

## 5. Scalability and capacity

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-SCA-01 | API instances shall be stateless; sessions and files shall not depend on local disk. | Deployment review |
| NFR-SCA-02 | Database access shall use bounded connection pooling compatible with Supabase/PgBouncer transaction mode. | Pool configuration test |
| NFR-SCA-03 | All collection endpoints shall support pagination and maximum page size. | Contract tests |
| NFR-SCA-04 | Long-running extraction, OCR, embedding, and assessment work shall run as background jobs with visible state. | Job-state tests |
| NFR-SCA-05 | The ChromaDB vector store shall use persistent storage and be rebuildable from PostgreSQL. | Rebuild runbook + drill |
| NFR-SCA-06 | The architecture shall support a 10× increase in projects and chunks without a redesign, only capacity changes. | Load-test plan review |

## 6. Maintainability and code quality

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-MNT-01 | Frontend, backend, and AI responsibilities shall remain in separate packages with explicit interfaces. | Dependency review |
| NFR-MNT-02 | Route handlers shall be thin; business logic shall live in services and pure engine modules. | Code review checklist |
| NFR-MNT-03 | All Python public functions and API schemas shall use type hints/Pydantic. TypeScript shall compile in strict mode. | `ruff`, `tsc`, CI |
| NFR-MNT-04 | Business rules shall be data-driven and versioned, never embedded in route handlers or prompts. | Rule review |
| NFR-MNT-05 | The API shall be versioned under `/api/v1`; breaking changes require a new version or an approved migration. | OpenAPI diff review |
| NFR-MNT-06 | Every behavior change shall include tests and documentation updates. | PR checklist |
| NFR-MNT-07 | Deterministic rule and evaluator modules shall have 100% branch coverage; backend overall ≥ 80%; critical frontend flows ≥ 70%. | Coverage report |
| NFR-MNT-08 | No duplicate models, routes, configuration, or utility functions. | Review checklist |
| NFR-MNT-09 | Linters and formatters shall pass before merge. | CI |
| NFR-MNT-10 | Architectural decisions shall be recorded as ADRs. | `docs/architecture/adr/` |

## 7. Accessibility and usability

Target: **WCAG 2.2 Level AA** for core officer workflows.

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-A11Y-01 | All interactive elements shall be keyboard operable with a visible focus indicator. | Keyboard walkthrough |
| NFR-A11Y-02 | Text and UI contrast shall meet 4.5:1 (normal text) and 3:1 (large text/UI). | Automated + manual check |
| NFR-A11Y-03 | `PASS`, `FAIL`, and `PENDING` shall be conveyed by text and icon, never colour alone. | Visual/status component test |
| NFR-A11Y-04 | Forms shall have programmatic labels, descriptions, and accessible error messages. | Component tests + axe |
| NFR-A11Y-05 | Layout shall remain usable at 200% zoom and 320 px viewport width. | Responsive checks |
| NFR-A11Y-06 | Loading, empty, error, and permission states shall be announced appropriately. | Screen-reader/live-region test |
| NFR-A11Y-07 | Motion shall respect `prefers-reduced-motion`. | CSS review |
| NFR-A11Y-08 | The interface shall support English and preserve Tamil text verbatim where cited. | Unicode rendering test |

## 8. Explainability and decision integrity

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-EXP-01 | Every recommendation shall state the evidence, score breakdown, scheme version, and source used. | Citation test |
| NFR-EXP-02 | Every compliance result shall cite rule ID, guideline version, clause, page range, and inputs used. | Traceability test |
| NFR-EXP-03 | A relevance score shall never be labelled eligibility or approval in API or UI. | Contract/UI copy test |
| NFR-EXP-04 | The LLM shall receive resolved statuses as read-only context and shall not write status fields. | Architecture + negative test |
| NFR-EXP-05 | Insufficient retrieval shall return `INSUFFICIENT_EVIDENCE` with the failed queries, not a best guess. | Retrieval test |
| NFR-EXP-06 | Conflicts between verified sources shall become review items, never silent choices. | Conflict tests |
| NFR-EXP-07 | The system shall store model provider, model name, prompt version, retrieval snapshot, and timestamp for every AI-assisted output. | Audit query test |
| NFR-EXP-08 | Extracted facts shall display page references and confidence; low-confidence facts require confirmation. | Extraction UI test |

## 9. Auditability

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-AUD-01 | Security-relevant and decision-relevant events shall be audit logged with actor, action, resource, request ID, and timestamp. | Event coverage test |
| NFR-AUD-02 | Audit records shall be append-only through the application; corrections are new events. | Permission/test evidence |
| NFR-AUD-03 | Issued report snapshots shall be immutable. | Trigger test |
| NFR-AUD-04 | Audit access shall be limited to `admin` and `auditor` roles within scope. | Authorization tests |
| NFR-AUD-05 | Audit records shall not contain secrets, tokens, or unnecessary document content. | Redaction test |
| NFR-AUD-06 | Audit retention shall follow the data owner's approved schedule, not an undocumented default. | Retention decision record |

## 10. Observability and operations

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-OBS-01 | Logs shall be structured JSON with request ID, route, status, latency, and user ID (pseudonymous where possible). | Log schema test |
| NFR-OBS-02 | Secrets and sensitive document text shall be redacted before logging. | Redaction test |
| NFR-OBS-03 | Metrics shall cover request rate, error rate, latency, DB pool saturation, job failures, and assessment outcomes. | Dashboard review |
| NFR-OBS-04 | Errors shall be traceable from frontend request ID to backend log entry. | Correlation test |
| NFR-OBS-05 | Alerts shall exist for elevated 5xx rates, failed migrations, failed backups, and stuck jobs. | Runbook review |
| NFR-OBS-06 | Deployment shall provide rollback instructions and a tested migration rollback path. | Release checklist |

## 11. Data quality and verifiability

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-DQ-01 | No production scheme fact shall exist without a source record, verification status, and effective date. | Constraint + test |
| NFR-DQ-02 | Synthetic data shall be labelled and excluded from production views and assessments. | Environment test |
| NFR-DQ-03 | Provisional data shall be visibly labelled and shall not produce `PASS`. | Integration test |
| NFR-DQ-04 | Superseded data shall remain reproducible for historical reports but shall not be used for new runs. | Retrieval filter test |
| NFR-DQ-05 | Every rule citation shall resolve to a document version and page range. | FK/citation test |
| NFR-DQ-06 | Currency shall use decimal amounts; percentages shall be bounded 0–100. | Schema/API test |

## 12. Compatibility, localisation, and interoperability

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-INT-01 | The API shall publish OpenAPI 3.x documentation that matches implemented routes. | `/docs` review |
| NFR-INT-02 | Dates shall use ISO 8601; currency shall be INR; percentages shall be explicit. | Schema review |
| NFR-INT-03 | The frontend shall target the current and previous major versions of Chrome, Edge, Firefox, and Safari. | Browser test matrix |
| NFR-INT-04 | Tamil text shall be stored and displayed as Unicode without lossy transliteration. | Encoding test |
| NFR-INT-05 | Exports shall be downloadable in an approved format (PDF/CSV/DOCX to be decided per report type). | Export contract test |
| NFR-INT-06 | External integrations shall be behind interfaces so the deterministic engine can run without an LLM provider. | Architecture review |

## 13. Release quality gates

A release is not production-ready until:

1. All **M** requirements for the release scope have passing tests.
2. No critical or high vulnerability is open without a documented exception.
3. Migrations apply and roll back on a disposable database.
4. Authorization and RLS tests pass with at least two officer scopes plus admin
   and auditor.
5. The two core workflows pass on controlled fixtures with citations intact.
6. No secret exists in the repository or frontend bundle.
7. Backup/restore and rollback have been exercised.
8. Known limitations are listed in the release report.

## 14. Open measurements requiring baselines

These are targets until measured on the actual deployment:

- Supabase plan limits (connections, storage, egress, function time).
- Render instance memory/CPU and cold-start behaviour.
- ChromaDB persistence and rebuild time.
- Tamil OCR and embedding quality.
- Actual PDF sizes and page counts in DRDA's DPRs.

Baselines must be recorded rather than assumed.
