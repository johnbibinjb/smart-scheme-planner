-- 0003 — Scheme catalogue, official sources and guideline documents
-- Reversible: 0003_catalogue_and_sources.down.sql
--
-- Every production-usable row is traceable to a source_record. A scheme
-- version cannot be marked verified without one (docs/business-rules/
-- data-authority-policy.md).

CREATE TABLE source_records (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title                  text NOT NULL,
    publisher              text NOT NULL,
    source_type            text NOT NULL
                           CHECK (source_type IN ('go', 'circular', 'guideline', 'portal', 'manual', 'act')),
    official_reference_no  text,
    url                    text CHECK (url IS NULL OR url ~ '^https?://'),
    retrieved_at           timestamptz NOT NULL,
    checksum_sha256        text,
    retrieved_by           uuid REFERENCES users(id),
    is_synthetic           boolean NOT NULL DEFAULT false,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT source_records_no_placeholder_url CHECK (url IS NULL OR url NOT LIKE '%replace_with%')
);

CREATE INDEX source_records_publisher_idx ON source_records (publisher);

CREATE TRIGGER source_records_touch_updated_at
    BEFORE UPDATE ON source_records
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE schemes (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code                      text NOT NULL UNIQUE,
    name                      text NOT NULL CHECK (length(btrim(name)) > 0),
    scheme_level              scheme_level NOT NULL,
    sponsoring_department_id  uuid REFERENCES departments(id),
    theme                     text,
    is_active                 boolean NOT NULL DEFAULT true,
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER schemes_touch_updated_at
    BEFORE UPDATE ON schemes
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE scheme_versions (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_id             uuid NOT NULL REFERENCES schemes(id) ON DELETE RESTRICT,
    version_no            integer NOT NULL CHECK (version_no > 0),
    effective_from        date NOT NULL,
    effective_to          date,
    verification_status   verification_status NOT NULL DEFAULT 'draft',
    source_record_id      uuid REFERENCES source_records(id),
    supersedes_version_id uuid REFERENCES scheme_versions(id),
    change_summary        text,
    is_synthetic          boolean NOT NULL DEFAULT false,
    verified_by           uuid REFERENCES users(id),
    verified_at           timestamptz,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT scheme_versions_unique UNIQUE (scheme_id, version_no),
    CONSTRAINT scheme_versions_date_range CHECK (effective_to IS NULL OR effective_from < effective_to),
    CONSTRAINT scheme_versions_verified_requires_source CHECK (
        verification_status <> 'verified' OR source_record_id IS NOT NULL
    ),
    CONSTRAINT scheme_versions_verified_requires_audit CHECK (
        verification_status <> 'verified' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL)
    ),
    CONSTRAINT scheme_versions_not_self_superseding CHECK (supersedes_version_id IS NULL OR supersedes_version_id <> id)
);

CREATE INDEX scheme_versions_lookup_idx ON scheme_versions (scheme_id, effective_from DESC);
CREATE INDEX scheme_versions_verified_idx
    ON scheme_versions (scheme_id)
    WHERE verification_status = 'verified';

CREATE TRIGGER scheme_versions_touch_updated_at
    BEFORE UPDATE ON scheme_versions
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

-- Superseding link must stay inside the same scheme and point backwards.
CREATE OR REPLACE FUNCTION app.check_scheme_version_supersede()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    prior record;
BEGIN
    IF NEW.supersedes_version_id IS NULL THEN
        RETURN NEW;
    END IF;
    SELECT scheme_id, version_no INTO prior
      FROM scheme_versions
     WHERE id = NEW.supersedes_version_id;
    IF prior.scheme_id IS DISTINCT FROM NEW.scheme_id OR prior.version_no >= NEW.version_no THEN
        RAISE EXCEPTION 'supersedes_version_id must reference an earlier version of the same scheme'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER scheme_versions_supersede_check
    BEFORE INSERT OR UPDATE ON scheme_versions
    FOR EACH ROW EXECUTE FUNCTION app.check_scheme_version_supersede();

CREATE TABLE guideline_documents (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id      uuid REFERENCES scheme_versions(id),
    source_record_id       uuid NOT NULL REFERENCES source_records(id),
    title                  text NOT NULL,
    doc_type               text NOT NULL
                           CHECK (doc_type IN ('scheme_guideline', 'go', 'amendment', 'format')),
    version_label          text,
    effective_from         date,
    effective_to           date,
    verification_status    verification_status NOT NULL DEFAULT 'draft',
    supersedes_document_id uuid REFERENCES guideline_documents(id),
    storage_path           text,
    page_count             integer CHECK (page_count IS NULL OR page_count > 0),
    language               text NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ta')),
    is_synthetic           boolean NOT NULL DEFAULT false,
    verified_by            uuid REFERENCES users(id),
    verified_at            timestamptz,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT guideline_documents_date_range CHECK (
        effective_to IS NULL OR effective_from IS NULL OR effective_from < effective_to
    ),
    CONSTRAINT guideline_documents_verified_requires_dates CHECK (
        verification_status <> 'verified' OR effective_from IS NOT NULL
    )
);

CREATE INDEX guideline_documents_scheme_version_idx ON guideline_documents (scheme_version_id);

CREATE TRIGGER guideline_documents_touch_updated_at
    BEFORE UPDATE ON guideline_documents
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE guideline_clauses (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    guideline_document_id  uuid NOT NULL REFERENCES guideline_documents(id) ON DELETE CASCADE,
    clause_no              text,
    parent_clause_id       uuid REFERENCES guideline_clauses(id),
    heading                text,
    text                   text NOT NULL CHECK (length(btrim(text)) > 0),
    page_from              integer NOT NULL CHECK (page_from > 0),
    page_to                integer NOT NULL CHECK (page_to >= page_from),
    created_at             timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX guideline_clauses_unique_no
    ON guideline_clauses (guideline_document_id, clause_no)
    WHERE clause_no IS NOT NULL;
CREATE INDEX guideline_clauses_document_idx ON guideline_clauses (guideline_document_id, page_from);

CREATE TABLE document_chunks (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    guideline_clause_id  uuid NOT NULL REFERENCES guideline_clauses(id) ON DELETE CASCADE,
    chunk_index          smallint NOT NULL CHECK (chunk_index >= 0),
    text                 text NOT NULL CHECK (length(btrim(text)) > 0),
    token_count          integer CHECK (token_count IS NULL OR token_count > 0),
    embedding_model      text,
    embedding_dim        integer CHECK (embedding_dim IS NULL OR embedding_dim > 0),
    vector_id            text UNIQUE,
    indexed_at           timestamptz,
    created_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_chunks_unique UNIQUE (guideline_clause_id, chunk_index),
    CONSTRAINT document_chunks_index_consistent CHECK (
        (vector_id IS NULL AND indexed_at IS NULL)
     OR (vector_id IS NOT NULL AND indexed_at IS NOT NULL AND embedding_model IS NOT NULL)
    )
);

COMMENT ON TABLE document_chunks IS
    'Canonical chunk text. ChromaDB holds only vectors keyed by vector_id and is rebuildable (ADR-0002).';

CREATE TABLE scheme_categories (
    id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code  text NOT NULL UNIQUE,
    name  text NOT NULL
);

CREATE TABLE scheme_category_links (
    scheme_id    uuid NOT NULL REFERENCES schemes(id) ON DELETE CASCADE,
    category_id  uuid NOT NULL REFERENCES scheme_categories(id) ON DELETE CASCADE,
    PRIMARY KEY (scheme_id, category_id)
);

-- rule_id is added as a real FK in 0005 once the rules table exists.
CREATE TABLE eligibility_criteria (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id   uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    criterion_code      text NOT NULL,
    title               text NOT NULL,
    description         text NOT NULL,
    applies_to          text NOT NULL CHECK (applies_to IN ('applicant', 'activity', 'location', 'beneficiary')),
    is_mandatory        boolean NOT NULL DEFAULT true,
    rule_id             uuid,
    clause_id           uuid REFERENCES guideline_clauses(id),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT eligibility_criteria_unique UNIQUE (scheme_version_id, criterion_code)
);

CREATE TRIGGER eligibility_criteria_touch_updated_at
    BEFORE UPDATE ON eligibility_criteria
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE permitted_activities (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id    uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    activity_code        text NOT NULL,
    description          text NOT NULL,
    max_funding_share_pct numeric(5,2) CHECK (max_funding_share_pct BETWEEN 0 AND 100),
    clause_id            uuid REFERENCES guideline_clauses(id),
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT permitted_activities_unique UNIQUE (scheme_version_id, activity_code)
);

CREATE TRIGGER permitted_activities_touch_updated_at
    BEFORE UPDATE ON permitted_activities
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE restrictions (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id  uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    restriction_code   text NOT NULL,
    description        text NOT NULL,
    severity           text NOT NULL DEFAULT 'blocking' CHECK (severity IN ('blocking', 'advisory')),
    clause_id          uuid REFERENCES guideline_clauses(id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT restrictions_unique UNIQUE (scheme_version_id, restriction_code)
);

CREATE TRIGGER restrictions_touch_updated_at
    BEFORE UPDATE ON restrictions
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE funding_conditions (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id       uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    component               text NOT NULL,
    funding_pattern         text NOT NULL
                            CHECK (funding_pattern IN ('ratio', 'ceiling', 'lumpsum', 'loan')),
    central_share_pct       numeric(5,2) CHECK (central_share_pct BETWEEN 0 AND 100),
    state_share_pct         numeric(5,2) CHECK (state_share_pct BETWEEN 0 AND 100),
    beneficiary_share_pct   numeric(5,2) CHECK (beneficiary_share_pct BETWEEN 0 AND 100),
    max_amount              numeric(14,2) CHECK (max_amount IS NULL OR max_amount >= 0),
    unit_basis              text,
    clause_id               uuid REFERENCES guideline_clauses(id),
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT funding_conditions_shares_sum CHECK (
        coalesce(central_share_pct, 0) + coalesce(state_share_pct, 0)
        + coalesce(beneficiary_share_pct, 0) <= 100
    )
);

CREATE TRIGGER funding_conditions_touch_updated_at
    BEFORE UPDATE ON funding_conditions
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE authorities (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code         text NOT NULL UNIQUE,
    name         text NOT NULL,
    govt_level   govt_level NOT NULL,
    contact_ref  text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER authorities_touch_updated_at
    BEFORE UPDATE ON authorities
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE scheme_authorities (
    scheme_version_id  uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    authority_id       uuid NOT NULL REFERENCES authorities(id),
    authority_role     text NOT NULL
                       CHECK (authority_role IN ('sanctioning', 'implementing', 'verifying', 'disbursing')),
    PRIMARY KEY (scheme_version_id, authority_id, authority_role)
);

CREATE TABLE required_documents (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id   uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    document_code       text NOT NULL,
    name                text NOT NULL,
    accepted_formats    text[] NOT NULL DEFAULT ARRAY['application/pdf'],
    issuer_authority_id uuid REFERENCES authorities(id),
    is_mandatory        boolean NOT NULL DEFAULT true,
    stage               text NOT NULL DEFAULT 'application'
                        CHECK (stage IN ('application', 'sanction', 'completion')),
    clause_id           uuid REFERENCES guideline_clauses(id),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT required_documents_unique UNIQUE (scheme_version_id, document_code)
);

CREATE TRIGGER required_documents_touch_updated_at
    BEFORE UPDATE ON required_documents
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

-- Pairwise convergence. Rows are unordered: the CHECK keeps a<b so the same
-- pair cannot be stored twice with different outcomes.
CREATE TABLE convergence_rules (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_a_id   uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    scheme_version_b_id   uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    outcome               convergence_outcome NOT NULL,
    conditions_text       text,
    max_combined_pct      numeric(5,2) CHECK (max_combined_pct BETWEEN 0 AND 100),
    clause_id             uuid NOT NULL REFERENCES guideline_clauses(id),
    verification_status   verification_status NOT NULL DEFAULT 'draft',
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT convergence_rules_ordered CHECK (scheme_version_a_id < scheme_version_b_id),
    CONSTRAINT convergence_rules_unique UNIQUE (scheme_version_a_id, scheme_version_b_id),
    CONSTRAINT convergence_rules_conditions_required CHECK (
        outcome = 'permitted' OR (conditions_text IS NOT NULL AND length(btrim(conditions_text)) > 0)
    )
);

CREATE TRIGGER convergence_rules_touch_updated_at
    BEFORE UPDATE ON convergence_rules
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE scheme_timeline_stages (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id  uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE CASCADE,
    stage              text NOT NULL
                       CHECK (stage IN ('concept', 'survey', 'dpr', 'approval', 'application', 'funding', 'implementation')),
    sequence           smallint NOT NULL CHECK (sequence > 0),
    title              text NOT NULL,
    typical_days       integer CHECK (typical_days IS NULL OR typical_days > 0),
    authority_id       uuid REFERENCES authorities(id),
    clause_id          uuid REFERENCES guideline_clauses(id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT scheme_timeline_stages_unique UNIQUE (scheme_version_id, stage, sequence)
);
