-- 0006 — Planning output, comparisons, convergence, roadmaps, reports, audit
-- Reversible: 0006_planning_reports_audit.down.sql

CREATE TABLE planning_runs (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id         uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status             run_status NOT NULL DEFAULT 'queued',
    objective_summary  text,
    model_provider     text,
    model_name         text,
    prompt_version     text,
    retrieval_snapshot jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(retrieval_snapshot) = 'array'),
    initiated_by       uuid NOT NULL REFERENCES users(id),
    started_at         timestamptz,
    completed_at       timestamptz,
    failure_reason     text,
    created_at         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX planning_runs_project_idx ON planning_runs (project_id, created_at DESC);

CREATE TABLE recommendations (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    planning_run_id    uuid NOT NULL REFERENCES planning_runs(id) ON DELETE CASCADE,
    scheme_version_id  uuid NOT NULL REFERENCES scheme_versions(id),
    rank               smallint NOT NULL CHECK (rank > 0),
    relevance_score    numeric(5,4) NOT NULL CHECK (relevance_score BETWEEN 0 AND 1),
    score_breakdown    jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(score_breakdown) = 'array'),
    excluded           boolean NOT NULL DEFAULT false,
    exclusion_reason   text,
    explanation        text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT recommendations_unique UNIQUE (planning_run_id, scheme_version_id),
    CONSTRAINT recommendations_exclusion_reason CHECK (NOT excluded OR exclusion_reason IS NOT NULL)
);

CREATE INDEX recommendations_run_rank_idx ON recommendations (planning_run_id, rank);

COMMENT ON COLUMN recommendations.relevance_score IS
    'Explainable relevance only. Never presented or stored as eligibility approval.';

CREATE TABLE recommendation_citations (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id uuid NOT NULL REFERENCES recommendations(id) ON DELETE CASCADE,
    clause_id         uuid NOT NULL REFERENCES guideline_clauses(id),
    relevance         numeric(5,4) CHECK (relevance BETWEEN 0 AND 1)
);

CREATE TABLE comparisons (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id  uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name        text NOT NULL,
    created_by  uuid NOT NULL REFERENCES users(id),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE comparison_items (
    comparison_id     uuid NOT NULL REFERENCES comparisons(id) ON DELETE CASCADE,
    scheme_version_id uuid NOT NULL REFERENCES scheme_versions(id),
    PRIMARY KEY (comparison_id, scheme_version_id)
);

CREATE TABLE convergence_assessments (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id             uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    planning_run_id        uuid REFERENCES planning_runs(id) ON DELETE SET NULL,
    scheme_version_a_id    uuid NOT NULL REFERENCES scheme_versions(id),
    scheme_version_b_id    uuid NOT NULL REFERENCES scheme_versions(id),
    outcome                convergence_outcome NOT NULL,
    convergence_rule_id    uuid REFERENCES convergence_rules(id),
    rationale              text NOT NULL CHECK (length(btrim(rationale)) > 0),
    created_at             timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT convergence_assessments_ordered CHECK (scheme_version_a_id < scheme_version_b_id),
    CONSTRAINT convergence_assessments_rule_required CHECK (
        outcome = 'insufficient_evidence' OR convergence_rule_id IS NOT NULL
    )
);

CREATE INDEX convergence_assessments_project_idx ON convergence_assessments (project_id);

CREATE TABLE roadmaps (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id  uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version     integer NOT NULL CHECK (version > 0),
    status      text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'reviewed', 'exported')),
    created_by  uuid NOT NULL REFERENCES users(id),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT roadmaps_unique_version UNIQUE (project_id, version)
);

CREATE TRIGGER roadmaps_touch_updated_at
    BEFORE UPDATE ON roadmaps
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE roadmap_stages (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    roadmap_id           uuid NOT NULL REFERENCES roadmaps(id) ON DELETE CASCADE,
    sequence             integer NOT NULL CHECK (sequence > 0),
    stage                text NOT NULL
                         CHECK (stage IN ('concept', 'survey', 'dpr', 'approval', 'application', 'funding', 'implementation')),
    title                text NOT NULL,
    description          text,
    authority_id         uuid REFERENCES authorities(id),
    clause_id            uuid REFERENCES guideline_clauses(id),
    depends_on_stage_id  uuid REFERENCES roadmap_stages(id),
    target_days          integer CHECK (target_days IS NULL OR target_days > 0),
    status               text NOT NULL DEFAULT 'planned'
                         CHECK (status IN ('planned', 'in_progress', 'done', 'blocked', 'not_applicable')),
    CONSTRAINT roadmap_stages_unique UNIQUE (roadmap_id, sequence)
);

CREATE TABLE reports (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id         uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    report_type        text NOT NULL CHECK (report_type IN ('compliance', 'planning', 'roadmap')),
    assessment_run_id  uuid REFERENCES assessment_runs(id),
    planning_run_id    uuid REFERENCES planning_runs(id),
    status             text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'issued')),
    content_snapshot   jsonb NOT NULL CHECK (jsonb_typeof(content_snapshot) = 'object'),
    storage_path       text,
    checksum_sha256    text CHECK (checksum_sha256 IS NULL OR checksum_sha256 ~ '^[0-9a-f]{64}$'),
    generated_by       uuid NOT NULL REFERENCES users(id),
    generated_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT reports_source_matches_type CHECK (
        (report_type = 'compliance' AND assessment_run_id IS NOT NULL)
        OR (report_type IN ('planning', 'roadmap') AND planning_run_id IS NOT NULL)
    )
);

CREATE INDEX reports_project_idx ON reports (project_id, generated_at DESC);

CREATE OR REPLACE FUNCTION app.guard_issued_report()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status = 'issued' THEN
            RAISE EXCEPTION 'issued reports cannot be deleted; issue a new version instead'
                USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.status = 'issued' THEN
        RAISE EXCEPTION 'issued reports are immutable; create a new report version instead'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reports_immutable_when_issued
    BEFORE UPDATE OR DELETE ON reports
    FOR EACH ROW EXECUTE FUNCTION app.guard_issued_report();

CREATE TABLE audit_events (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_user_id  uuid REFERENCES users(id),
    action         text NOT NULL CHECK (length(btrim(action)) > 0),
    entity_type    text,
    entity_id      uuid,
    before         jsonb,
    after          jsonb,
    request_id     text,
    ip_address     inet,
    user_agent     text,
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX audit_events_entity_idx ON audit_events (entity_type, entity_id, created_at DESC);
CREATE INDEX audit_events_actor_idx ON audit_events (actor_user_id, created_at DESC);

CREATE OR REPLACE FUNCTION app.guard_audit_append_only()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit_events is append-only: % is not permitted', TG_OP
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER audit_events_append_only
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION app.guard_audit_append_only();
