-- 0005 — Rules, rule sets, assessment runs, deterministically produced results
-- Reversible: 0005_rules_and_assessment.down.sql
--
-- The database refuses to hold a verified rule without a clause citation and a
-- reviewer other than the author. Overlapping verified rule sets for one scheme
-- version are rejected with 23P01 so a run can never silently choose one.

CREATE TABLE rule_sets (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_version_id   uuid NOT NULL REFERENCES scheme_versions(id) ON DELETE RESTRICT,
    name                text NOT NULL,
    effective_from      date NOT NULL,
    effective_to        date,
    verification_status verification_status NOT NULL DEFAULT 'draft',
    is_synthetic        boolean NOT NULL DEFAULT false,
    created_by          uuid REFERENCES users(id),
    reviewed_by         uuid REFERENCES users(id),
    published_at        timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT rule_sets_date_range CHECK (effective_to IS NULL OR effective_from < effective_to),
    CONSTRAINT rule_sets_four_eyes CHECK (reviewed_by IS NULL OR reviewed_by <> created_by),
    CONSTRAINT rule_sets_verified_audit CHECK (
        verification_status <> 'verified'
        OR (reviewed_by IS NOT NULL AND published_at IS NOT NULL)
    )
);

CREATE INDEX rule_sets_scheme_version_idx ON rule_sets (scheme_version_id);

CREATE TRIGGER rule_sets_touch_updated_at
    BEFORE UPDATE ON rule_sets
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE OR REPLACE FUNCTION app.check_rule_set_overlap()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.verification_status <> 'verified' THEN
        RETURN NEW;
    END IF;
    IF EXISTS (
        SELECT 1
          FROM rule_sets existing
         WHERE existing.scheme_version_id = NEW.scheme_version_id
           AND existing.verification_status = 'verified'
           AND existing.id <> NEW.id
           AND daterange(existing.effective_from, coalesce(existing.effective_to, 'infinity'::date), '[)')
            && daterange(NEW.effective_from, coalesce(NEW.effective_to, 'infinity'::date), '[)')
    ) THEN
        RAISE EXCEPTION
            'overlapping verified rule_sets for scheme_version % — resolve the conflict, do not pick one silently',
            NEW.scheme_version_id
            USING ERRCODE = '23P01';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER rule_sets_no_overlap
    BEFORE INSERT OR UPDATE ON rule_sets
    FOR EACH ROW EXECUTE FUNCTION app.check_rule_set_overlap();

CREATE TABLE rules (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_set_id         uuid NOT NULL REFERENCES rule_sets(id) ON DELETE CASCADE,
    rule_code           text NOT NULL CHECK (rule_code ~ '^[A-Z0-9][A-Z0-9_-]{2,63}$'),
    category            rule_category NOT NULL,
    severity            text NOT NULL DEFAULT 'blocking' CHECK (severity IN ('blocking', 'advisory')),
    title               text NOT NULL,
    description         text NOT NULL,
    required_inputs     jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(required_inputs) = 'array'),
    expression          jsonb NOT NULL CHECK (jsonb_typeof(expression) = 'object'),
    expected_evidence   jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(expected_evidence) = 'object'),
    clause_id           uuid REFERENCES guideline_clauses(id),
    verification_status verification_status NOT NULL DEFAULT 'draft',
    author_id           uuid REFERENCES users(id),
    reviewer_id         uuid REFERENCES users(id),
    reviewed_at         timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT rules_unique_code UNIQUE (rule_set_id, rule_code),
    CONSTRAINT rules_four_eyes CHECK (reviewer_id IS NULL OR reviewer_id <> author_id),
    CONSTRAINT rules_verified_requires_citation CHECK (
        verification_status <> 'verified'
        OR (clause_id IS NOT NULL AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);

CREATE INDEX rules_rule_set_idx ON rules (rule_set_id, category);

CREATE TRIGGER rules_touch_updated_at
    BEFORE UPDATE ON rules
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

ALTER TABLE eligibility_criteria
    ADD CONSTRAINT eligibility_criteria_rule_fk
    FOREIGN KEY (rule_id) REFERENCES rules(id) ON DELETE SET NULL;

CREATE TABLE assessment_runs (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id              uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    scheme_version_id       uuid NOT NULL REFERENCES scheme_versions(id),
    rule_set_id             uuid NOT NULL REFERENCES rule_sets(id),
    guideline_document_id   uuid NOT NULL REFERENCES guideline_documents(id),
    status                  run_status NOT NULL DEFAULT 'queued',
    evidence_sufficiency    evidence_sufficiency,
    model_provider          text,
    model_name              text,
    prompt_version          text,
    retrieval_snapshot      jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(retrieval_snapshot) = 'array'),
    initiated_by            uuid NOT NULL REFERENCES users(id),
    started_at              timestamptz,
    completed_at            timestamptz,
    failure_reason          text,
    created_at              timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT assessment_runs_failure_reason CHECK (
        status IN ('queued', 'running', 'completed', 'needs_review') OR failure_reason IS NOT NULL
    )
);

CREATE INDEX assessment_runs_project_idx ON assessment_runs (project_id, created_at DESC);

CREATE TABLE check_results (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_run_id    uuid NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
    rule_id              uuid NOT NULL REFERENCES rules(id),
    status               check_status NOT NULL,
    reason               text NOT NULL CHECK (length(btrim(reason)) > 0),
    inputs_used          jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(inputs_used) = 'object'),
    clause_id            uuid REFERENCES guideline_clauses(id),
    evidence_document_id uuid REFERENCES project_documents(id),
    evidence_page_no     integer CHECK (evidence_page_no IS NULL OR evidence_page_no > 0),
    explanation          text,
    explanation_model    text,
    created_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT check_results_unique_per_run UNIQUE (assessment_run_id, rule_id),
    CONSTRAINT check_results_page_requires_document CHECK (
        evidence_page_no IS NULL OR evidence_document_id IS NOT NULL
    )
);

CREATE INDEX check_results_run_idx ON check_results (assessment_run_id, status);

COMMENT ON COLUMN check_results.status IS
    'Written only by the deterministic evaluator (app.write_context = evaluator). Never by an LLM.';

CREATE TABLE assessment_missing_items (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_run_id      uuid NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
    item_type              missing_item_type NOT NULL,
    description            text NOT NULL,
    rule_id                uuid REFERENCES rules(id),
    required_document_code text,
    corrective_action      text,
    priority               smallint NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
    created_at             timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX assessment_missing_items_run_idx ON assessment_missing_items (assessment_run_id);

CREATE TABLE officer_reviews (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_run_id       uuid NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
    reviewer_id             uuid NOT NULL REFERENCES users(id),
    note                    text NOT NULL CHECK (length(btrim(note)) > 0),
    disagrees_with_result   boolean NOT NULL DEFAULT false,
    created_at              timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX officer_reviews_run_idx ON officer_reviews (assessment_run_id);
