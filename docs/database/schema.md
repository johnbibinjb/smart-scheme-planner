# Database Schema Design

Status: Phase 1 implemented, extended in Phase 2 · Companion: [`er-model.md`](er-model.md), [`rls.md`](rls.md)

> **This is design documentation, not migration SQL.** The executable, ordered,
> reversible migrations live in `backend/migrations/`. Column definitions here
> are descriptive; when the two disagree, fix the disagreement in the same
> change, never silently.

## 0. Conventions

- Primary keys: `id uuid PRIMARY KEY DEFAULT gen_random_uuid()`.
- **No contrib extensions are required.** `pgcrypto`, `citext` and `btree_gist`
  are not assumed to exist on the target PostgreSQL build. `gen_random_uuid()`
  is core since PostgreSQL 13; email uniqueness uses a `lower(email)` unique
  index; overlap protection uses a trigger (see §F).
- Synthetic data is flagged with `is_synthetic` on `source_records`,
  `scheme_versions`, `guideline_documents` and `rule_sets`. RLS hides those rows
  unless `app.env` is `development` or `test`.
- Timestamps: `created_at`, `updated_at timestamptz NOT NULL DEFAULT now()`
  (unless stated otherwise for immutable tables).
- `created_by uuid REFERENCES users(id)` on officer-authored rows.
- Soft state is an explicit status enum, never a nullable timestamp.
- JSONB is used only where the shape is genuinely source-specific
  (`score_breakdown`, `inputs_used`, `content_snapshot`, rule expressions). Core
  relational facts are columns.
- Money: `numeric(14,2)`, never float. Percentages: `numeric(5,2)` with
  `CHECK BETWEEN 0 AND 100`.
- Every `verified` row records `verified_by` and `verified_at`.

### Enum domains

| Domain | Values |
|---|---|
| `verification_status` | `draft`, `pending_verification`, `verified`, `superseded`, `rejected` |
| `govt_level` | `central`, `state`, `district`, `block`, `panchayat` |
| `scheme_level` | `central`, `state`, `district_fund`, `special_purpose_fund` |
| `role_code` | `admin`, `district_officer`, `block_officer`, `panchayat_officer`, `auditor` |
| `scope_type` | `global`, `district`, `block`, `panchayat` |
| `project_status` | `draft`, `planning`, `compliance_review`, `roadmap_ready`, `archived` |
| `rule_category` | `eligibility`, `financial`, `activity_permitted`, `activity_prohibited`, `documentation`, `approval`, `timeline`, `beneficiary` |
| `check_status` | `PASS`, `FAIL`, `PENDING` |
| `run_status` | `queued`, `running`, `completed`, `failed`, `needs_review` |
| `evidence_sufficiency` | `sufficient`, `partial`, `insufficient` |
| `upload_status` | `uploaded`, `validating`, `extracting`, `extracted`, `failed`, `quarantined` |
| `extraction_method` | `text_layer`, `ocr` |
| `fact_status` | `extracted`, `confirmed`, `corrected`, `rejected` |
| `convergence_outcome` | `permitted`, `restricted`, `prohibited`, `insufficient_evidence` |
| `missing_item_type` | `document`, `approval`, `financial`, `evidence`, `data` |

---

## A. Identity, organisation, geography

### `departments`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `code` | text | UQ, e.g. `DRDA_KK` |
| `name` | text | NOT NULL |
| `govt_level` | `govt_level` | NOT NULL |
| `parent_id` | uuid | FK → departments(id) |
| `is_active` | boolean | default true |

### `users`

Identity (credentials, email verification, MFA, lockout) belongs to Supabase
Auth — see [ADR-0001](../architecture/adr/0001-auth-and-rls.md). This table owns
**authorisation and profile** only. There is deliberately no password column.

| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK — identical to `auth.users.id` and the JWT `sub` |
| `email` | text | NOT NULL, unique on `lower(email)` — mirrored from Supabase, not editable here |
| `full_name` | text | NOT NULL |
| `auth_provider` | text | default `supabase`; `local` reserved for the dev-only fallback provider |
| `is_active` | boolean | default true — an admin can disable access without deleting history |
| `last_sign_in_at` | timestamptz | NULL, informational mirror |
| `profile_synced_at` | timestamptz | last reconciliation with `auth.users` |

`auth.users` owns credentials; `public.users` owns roles and scope. Deleting an
identity in Supabase does not delete this row (audit history must survive); it
sets `is_active = false` after reconciliation.

### `roles`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `code` | `role_code` | UQ |
| `name` | text | NOT NULL |
| `description` | text | |

### `user_roles`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → users |
| `role_id` | uuid | FK → roles |
| `scope_type` | `scope_type` | NOT NULL, default `global` |
| `district_id` | uuid | FK → districts, set only when `scope_type='district'` |
| `block_id` | uuid | FK → blocks, set only when `scope_type='block'` |
| `panchayat_id` | uuid | FK → panchayats, set only when `scope_type='panchayat'` |
| `granted_by` | uuid | FK → users |
| `granted_at` | timestamptz | default now() |

Three nullable FK columns replace a polymorphic `scope_id` so referential
integrity is real, not conventional. `CHECK` enforces that exactly the column
named by `scope_type` is populated; a unique index over the coalesced columns
prevents duplicate grants.

### `officer_profiles`
| Column | Type | Notes |
|---|---|---|
| `user_id` | uuid | PK, FK → users |
| `designation` | text | NOT NULL |
| `employee_code` | text | UQ, nullable |
| `department_id` | uuid | FK → departments |

### `districts` / `blocks` / `panchayats`
`districts(id, code UQ, name, state_code default 'TN')`;
`blocks(id, district_id FK, code UQ, name)`;
`panchayats(id, block_id FK, code UQ, name, village_type)`.
Codes are official references and must not be invented.

---

## B. Scheme catalogue

### `schemes`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `code` | text | UQ, official short code or internal slug |
| `name` | text | NOT NULL |
| `scheme_level` | `scheme_level` | NOT NULL |
| `sponsoring_department_id` | uuid | FK → departments |
| `theme` | text | |
| `is_active` | boolean | default true |

### `scheme_versions`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_id` | uuid | FK → schemes |
| `version_no` | integer | NOT NULL |
| `effective_from` | date | NOT NULL |
| `effective_to` | date | NULL = open |
| `verification_status` | `verification_status` | default `draft` |
| `source_record_id` | uuid | FK → source_records, NULL until sourced |
| `supersedes_version_id` | uuid | FK → scheme_versions (same scheme) |
| `change_summary` | text | required when > v1 |
| `is_synthetic` | boolean | default false; hidden unless `app.env` is development/test |
| `verified_by` | uuid | FK → users |
| `verified_at` | timestamptz | |

UQ `(scheme_id, version_no)`; `CHECK (effective_from < effective_to)`; **no version may be `verified` without `source_record_id`** (I2/I1 family).

### `scheme_categories` / `scheme_category_links`
`scheme_categories(id, code UQ, name)`; link table `(scheme_id, category_id)` PK.

### `eligibility_criteria`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_version_id` | uuid | FK, NOT NULL |
| `criterion_code` | text | UQ per version |
| `title` | text | NOT NULL |
| `description` | text | plain-language quote of the condition |
| `applies_to` | text | `applicant` \| `activity` \| `location` \| `beneficiary` |
| `is_mandatory` | boolean | default true |
| `rule_id` | uuid | FK → rules, **nullable** — null means "not yet machine-evaluable" and must surface as a gap |

### `permitted_activities`
`id, scheme_version_id FK, activity_code, description, max_funding_share_pct numeric(5,2), clause_id FK → guideline_clauses`.
UQ `(scheme_version_id, activity_code)`.

### `restrictions`
`id, scheme_version_id FK, restriction_code, description, severity text ('blocking'|'advisory'), clause_id FK`.
UQ `(scheme_version_id, restriction_code)`.

### `funding_conditions`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_version_id` | uuid | FK |
| `component` | text | e.g. `civil_works`, `equipment`, `capacity_building` |
| `funding_pattern` | text | `ratio` \| `ceiling` \| `lumpsum` \| `loan` |
| `central_share_pct` / `state_share_pct` / `beneficiary_share_pct` | numeric(5,2) | mutually constrained; sum ≤ 100 |
| `max_amount` | numeric(14,2) | NULL = no stated ceiling |
| `unit_basis` | text | `per_work` \| `per_beneficiary` \| `per_hectare` … |
| `clause_id` | uuid | FK → guideline_clauses |

### `required_documents`
`id, scheme_version_id FK, document_code, name, accepted_formats text[], issuer_authority_id FK → authorities, is_mandatory bool, stage text ('application'|'sanction'|'completion'), clause_id FK`.
UQ `(scheme_version_id, document_code)`.

### `authorities` / `scheme_authorities`
`authorities(id, code UQ, name, govt_level, contact_ref)`;
`scheme_authorities(scheme_version_id, authority_id, authority_role text, PK(all))` where role ∈ `sanctioning|implementing|verifying|disbursing`.

### `convergence_rules`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_version_a_id` | uuid | FK, NOT NULL |
| `scheme_version_b_id` | uuid | FK, NOT NULL, `> a` |
| `outcome` | `convergence_outcome` | NOT NULL |
| `conditions_text` | text | required unless `permitted` |
| `max_combined_pct` | numeric(5,2) | optional cap on combined assistance |
| `clause_id` | uuid | FK → guideline_clauses, NOT NULL |
| `verification_status` | `verification_status` | default `draft` |

UQ `(scheme_version_a_id, scheme_version_b_id)`; `CHECK (scheme_version_a_id < scheme_version_b_id)`. **No convergence claim may be produced without a row here** — absence renders `insufficient_evidence`.

### `scheme_timeline_stages`
`id, scheme_version_id FK, stage text ('concept'|'survey'|'dpr'|'approval'|'application'|'funding'|'implementation'), sequence int, title, typical_days int, authority_id FK, clause_id FK`.
UQ `(scheme_version_id, stage, sequence)`.

---

## C. Sources and guideline documents

### `source_records`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `title` | text | NOT NULL |
| `publisher` | text | NOT NULL — department/agency as printed |
| `source_type` | text | `go` \| `circular` \| `guideline` \| `portal` \| `manual` \| `act` |
| `official_reference_no` | text | G.O. number etc.; NULL if none published |
| `url` | text | official URL only |
| `retrieved_at` | timestamptz | NOT NULL |
| `checksum_sha256` | text | of the fetched artefact |
| `retrieved_by` | uuid | FK → users |

### `guideline_documents`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_version_id` | uuid | FK, nullable (general guidelines) |
| `source_record_id` | uuid | FK, NOT NULL |
| `title` | text | NOT NULL |
| `doc_type` | text | `scheme_guideline` \| `go` \| `amendment` \| `format` |
| `version_label` | text | as printed on the document |
| `effective_from` / `effective_to` | date | nullable where the source gives no date — a null date lowers confidence, it does not permit guessing |
| `verification_status` | `verification_status` | default `draft` |
| `supersedes_document_id` | uuid | FK → guideline_documents |
| `storage_path` | text | private bucket path |
| `page_count` | integer | |
| `language` | text | `en` \| `ta` |
| `verified_by` / `verified_at` | uuid / timestamptz | |

### `guideline_clauses`
`id, guideline_document_id FK, clause_no text, parent_clause_id FK, heading, text NOT NULL, page_from int NOT NULL, page_to int`.
UQ `(guideline_document_id, clause_no)` where `clause_no IS NOT NULL`.
**A citation is always `(document, clause_no, page_from, page_to)`.**

### `document_chunks`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK — also the Chroma metadata id |
| `guideline_clause_id` | uuid | FK, NOT NULL |
| `chunk_index` | smallint | order within clause |
| `text` | text | canonical text; Chroma is rebuildable from this |
| `token_count` | integer | |
| `embedding_model` | text | e.g. the pinned sentence-transformer name |
| `embedding_dim` | integer | |
| `vector_id` | text | UQ; Chroma id |
| `indexed_at` | timestamptz | NULL = not yet indexed |

---

## D. Projects

### `projects`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `code` | text | UQ, human reference e.g. `KK/PANCH/2026/001` |
| `title` | text | NOT NULL |
| `objective_text` | text | officer's plain-language goal |
| `department_id` | uuid | FK |
| `district_id` / `block_id` / `panchayat_id` | uuid | nullable FKs, at least `district_id` NOT NULL |
| `status` | `project_status` | default `draft` |
| `estimated_cost` | numeric(14,2) | nullable |
| `fiscal_year` | text | e.g. `2026-27` |
| `created_by` | uuid | FK → users |

### Satellite tables
- `project_locations(id, project_id FK, latitude numeric(9,6), longitude numeric(9,6), location_type, address)`
- `project_objectives(id, project_id FK, statement, sequence)`
- `project_budgets(id, project_id FK, component, amount numeric(14,2), funding_source_hint, fiscal_year)`
- `project_activities(id, project_id FK, activity_code, description, quantity numeric(12,2), unit, estimated_cost)`
- `project_status_history(id, project_id FK, from_status, to_status, changed_by, changed_at, note)`

`projects.status` changes are only ever written through the service that also
writes `project_status_history`.

---

## E. Documents and extracted facts

### `project_documents`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `project_id` | uuid | FK, NOT NULL |
| `document_type` | text | `dpr` \| `estimate` \| `administrative_approval` \| `land_record` \| `beneficiary_list` \| `other` |
| `original_filename` | text | NOT NULL |
| `mime_type` | text | declared |
| `detected_mime_type` | text | sniffed by content |
| `size_bytes` | bigint | `CHECK (size_bytes > 0 AND size_bytes <= 26214400)` (25 MB) |
| `checksum_sha256` | text | NOT NULL, UQ per project (duplicate upload detection) |
| `storage_path` | text | private bucket |
| `page_count` | integer | |
| `upload_status` | `upload_status` | default `uploaded` |
| `ocr_used` | boolean | default false |
| `failure_reason` | text | populated on `failed`/`quarantined` |
| `uploaded_by` | uuid | FK |

`CHECK (mime_type = detected_mime_type)` is enforced at upload time by the
service; mismatches are `quarantined`, not stored silently.

### `document_pages`
`id, project_document_id FK, page_no int, text text, extraction_method extraction_method, ocr_confidence numeric(5,4), width_px, height_px`
UQ `(project_document_id, page_no)`.

### `extracted_facts`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `project_id` | uuid | FK — denormalised for policy checks |
| `project_document_id` | uuid | FK |
| `document_page_id` | uuid | FK, nullable |
| `field_key` | text | must match a key used in some `rules.required_inputs` |
| `value_text` / `value_num` / `value_bool` / `value_date` / `value_json` | typed | exactly one non-null |
| `confidence` | numeric(5,4) | 0–1 |
| `extraction_model` | text | NULL for manual entry |
| `prompt_version` | text | |
| `status` | `fact_status` | default `extracted` |
| `reviewed_by` | uuid | FK → users |
| `reviewed_at` | timestamptz | |
| `reviewer_note` | text | required when `status='corrected'` |

`CHECK` exactly one value column non-null. `confidence < 0.85` requires
`status IN ('confirmed','corrected')` before the evaluator may use it.

### `processing_jobs`
Added by migration `0008` as the durable state machine for extraction, OCR,
embedding indexing, planning, compliance and report work. Phase 4 executes the
work synchronously in the request; the table records job state, but no worker
consumes the queue yet.

| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `job_type` | `processing_job_type` | `document_extraction` \| `ocr` \| `embedding_index` \| `planning` \| `compliance` \| `report_generation` |
| `status` | `processing_job_status` | `queued` \| `running` \| `succeeded` \| `failed` \| `cancelled` |
| `project_id` / `project_document_id` / `guideline_document_id` | uuid | nullable FKs; at least one anchor is required |
| `progress_pct` | smallint | 0–100, default 0 |
| `attempts` / `max_attempts` | smallint | `attempts <= max_attempts`, `max_attempts` 1–10 |
| `requested_by` | uuid | FK → users |
| `started_at` / `completed_at` | timestamptz | completion cannot precede start |
| `error_message` | text | required when `status='failed'` |
| `details` | jsonb | object, non-sensitive job metadata only |
| `created_at` / `updated_at` | timestamptz | `updated_at` maintained by trigger |

Checks: `processing_jobs_anchor_required`, `processing_jobs_attempts_within_limit`,
`processing_jobs_failure_reason`, `processing_jobs_completion_order`. Visibility
follows the anchor record through RLS, so an out-of-scope project hides its jobs
automatically.

---

## F. Rules

### `rule_sets`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `scheme_version_id` | uuid | FK, NOT NULL |
| `name` | text | NOT NULL |
| `effective_from` / `effective_to` | date | NOT NULL / nullable |
| `verification_status` | `verification_status` | default `draft` |
| `created_by` / `reviewed_by` | uuid | FK → users; must differ (four-eyes) |
| `published_at` | timestamptz | required before `verified` |
| `is_synthetic` | boolean | default false; hidden unless `app.env` is development/test |

Overlap protection is a `BEFORE INSERT OR UPDATE` trigger
(`app.check_rule_set_overlap`) raising SQLSTATE `23P01`. A GiST exclusion
constraint would be the natural tool, but `btree_gist` is a contrib extension
and the target PostgreSQL build may not provide it; the trigger works without
extensions and produces the same guarantee. Applied behaviour is covered by
`tests/test_02_constraints.py::test_overlapping_verified_rule_sets_rejected`.

### `rules`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `rule_set_id` | uuid | FK, NOT NULL |
| `rule_code` | text | e.g. `KKH_SCH_A_ELIG_001`, UQ per rule set |
| `category` | `rule_category` | NOT NULL |
| `severity` | text | `blocking` \| `advisory` |
| `title` | text | NOT NULL |
| `description` | text | NOT NULL |
| `required_inputs` | jsonb | array of `{key, type, unit?, enum_values?}` — the constrained input contract |
| `expression` | jsonb | safe expression tree; see `business-rules/rule-model.md` |
| `expected_evidence` | jsonb | `{documents:[...], clauses:[...], facts:[...]}` |
| `clause_id` | uuid | FK → guideline_clauses, NOT NULL before `verified` |
| `verification_status` | `verification_status` | default `draft` |
| `author_id` / `reviewer_id` | uuid | FK |
| `reviewed_at` | timestamptz | |

Validation rules: `required_inputs` keys ⊆ known field vocabulary;
`expression` node types ⊆ allow-list; every referenced input key present in
`required_inputs`.

---

## G. Assessment output (Engine B)

### `assessment_runs`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `project_id` | uuid | FK, NOT NULL |
| `scheme_version_id` | uuid | FK, NOT NULL |
| `rule_set_id` | uuid | FK, NOT NULL |
| `guideline_document_id` | uuid | FK, NOT NULL |
| `status` | `run_status` | default `queued` |
| `evidence_sufficiency` | `evidence_sufficiency` | |
| `model_provider` / `model_name` / `prompt_version` | text | what explained it |
| `retrieval_snapshot` | jsonb | chunk ids + scores used |
| `initiated_by` | uuid | FK → users |
| `started_at` / `completed_at` | timestamptz | |
| `failure_reason` | text | |

### `check_results`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `assessment_run_id` | uuid | FK, NOT NULL |
| `rule_id` | uuid | FK, NOT NULL |
| `status` | `check_status` | NOT NULL — written only by the evaluator |
| `reason` | text | NOT NULL, deterministic text |
| `inputs_used` | jsonb | field key → value + source (`fact_id` or `manual`) |
| `clause_id` | uuid | FK → guideline_clauses |
| `evidence_document_id` / `evidence_page_no` | uuid / int | |
| `explanation` | text | LLM prose, additive only |
| `explanation_model` | text | |
| `created_at` | timestamptz | |

UQ `(assessment_run_id, rule_id)`.

### `assessment_missing_items`
`id, assessment_run_id FK, item_type missing_item_type, description, rule_id FK, required_document_code, corrective_action, priority smallint`.

### `officer_reviews`
`id, assessment_run_id FK, reviewer_id FK → users, note NOT NULL, disagrees_with_result boolean, created_at`.
Officer review never mutates `check_results`.

---

## H. Planning output (Engine A)

### `planning_runs`
`id, project_id FK, status run_status, objective_summary, model_provider, model_name, prompt_version, retrieval_snapshot jsonb, initiated_by, started_at, completed_at, failure_reason`.

### `recommendations`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `planning_run_id` | uuid | FK, NOT NULL |
| `scheme_version_id` | uuid | FK, NOT NULL |
| `rank` | smallint | |
| `relevance_score` | numeric(5,4) | 0–1, **relevance only** |
| `score_breakdown` | jsonb | `[{criterion, points, max, evidence}]` |
| `excluded` | boolean | default false |
| `exclusion_reason` | text | required when `excluded` |
| `explanation` | text | LLM prose, additive only |

`CHECK (relevance_score >= 0 AND relevance_score <= 1)`; `CHECK (NOT excluded OR exclusion_reason IS NOT NULL)`.
**No column in this table may be named or displayed as eligibility approval.**

### `recommendation_citations`
`id, recommendation_id FK, clause_id FK, relevance numeric(5,4)`.

### `comparisons` / `comparison_items`
`comparisons(id, project_id FK, name, created_by)`;
`comparison_items(comparison_id, scheme_version_id, PK pair)`.

### `convergence_assessments`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `project_id` | uuid | FK |
| `scheme_version_a_id` / `scheme_version_b_id` | uuid | FK, a < b |
| `outcome` | `convergence_outcome` | NOT NULL |
| `convergence_rule_id` | uuid | FK — **NULL only when `outcome='insufficient_evidence'`** |
| `rationale` | text | |

`CHECK (outcome = 'insufficient_evidence' OR convergence_rule_id IS NOT NULL)`.

### `roadmaps` / `roadmap_stages`
`roadmaps(id, project_id FK, version int, status, created_by)` UQ `(project_id, version)`;
`roadmap_stages(id, roadmap_id FK, sequence, stage, title, description, authority_id, clause_id, depends_on_stage_id FK, target_days, status)`.

---

## I. Reports and audit

### `reports`
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `project_id` | uuid | FK, NOT NULL |
| `report_type` | text | `compliance` \| `planning` \| `roadmap` |
| `assessment_run_id` / `planning_run_id` | uuid | FK, one required by type |
| `status` | text | `draft` \| `issued` |
| `content_snapshot` | jsonb | immutable once `issued` |
| `storage_path` | text | generated PDF |
| `checksum_sha256` | text | |
| `generated_by` | uuid | FK → users |
| `generated_at` | timestamptz | |

### `audit_events`
| Column | Type | Notes |
|---|---|---|
| `id` | bigint | PK, identity |
| `actor_user_id` | uuid | FK → users, nullable for system events |
| `action` | text | e.g. `scheme_version.verified`, `assessment.completed` |
| `entity_type` / `entity_id` | text / uuid | |
| `before` / `after` | jsonb | redacted: no passwords, tokens, or document body text |
| `request_id` | text | correlates with structured logs |
| `ip_address` | inet | |
| `user_agent` | text | |
| `created_at` | timestamptz | default now() |

Append-only: no `UPDATE`/`DELETE` policy for any application role.

---

## J. Index plan (minimum)

| Index | Reason |
|---|---|
| `scheme_versions (scheme_id, effective_from DESC)` | resolve applicable version |
| `scheme_versions (verification_status) WHERE verification_status='verified'` | retrieval filter |
| partial index on verified/effective versions | candidate search |
| `document_chunks (guideline_clause_id)` | citation join |
| `rules (rule_set_id, category)` | evaluation batching |
| `check_results (assessment_run_id, status)` | report assembly |
| `extracted_facts (project_id, field_key)` | input resolution |
| `project_documents (checksum_sha256)` | duplicate detection |
| `audit_events (entity_type, entity_id, created_at DESC)` | trail queries |
| `recommendations (planning_run_id, rank)` | ordered display |
| `processing_jobs (status, created_at)` | queue polling |
| `processing_jobs (project_id / project_document_id / guideline_document_id, created_at DESC)` | per-record activity |

## K. Out of scope for Phase 1

- Notification/email tables.
- Multi-tenant organisation switching.
- GIS geometry columns beyond lat/long (upgrade path: PostGIS).
- Full-text search configuration beyond default `simple` until Tamil text is
  confirmed (language of source documents is still unknown — see
  `business-rules/data-authority-policy.md`).
- Async workers, queue polling and retry execution. The `processing_jobs` table
  and its constraints exist from migration `0008`; Phase 4 services execute work
  synchronously and nothing consumes the queue yet.
