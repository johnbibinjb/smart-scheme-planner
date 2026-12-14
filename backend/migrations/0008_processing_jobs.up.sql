-- 0008 — Durable processing jobs for extraction, indexing and engine runs
-- Reversible: 0008_processing_jobs.down.sql
--
-- Phase 2 adds a single tracking table so asynchronous work has an auditable
-- state machine. The actual workers arrive with the AI engines in Phase 4.
-- A job must be anchored to a project, a project document, or a guideline
-- document; it may not float free of the records it is allowed to touch.

CREATE TYPE processing_job_type AS ENUM (
    'document_extraction',
    'ocr',
    'embedding_index',
    'planning',
    'compliance',
    'report_generation'
);

CREATE TYPE processing_job_status AS ENUM (
    'queued',
    'running',
    'succeeded',
    'failed',
    'cancelled'
);

CREATE TABLE processing_jobs (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_type              processing_job_type NOT NULL,
    status                processing_job_status NOT NULL DEFAULT 'queued',
    project_id            uuid REFERENCES projects(id) ON DELETE CASCADE,
    project_document_id   uuid REFERENCES project_documents(id) ON DELETE CASCADE,
    guideline_document_id uuid REFERENCES guideline_documents(id) ON DELETE CASCADE,
    progress_pct          smallint NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
    attempts              smallint NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts          smallint NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 10),
    requested_by          uuid REFERENCES users(id),
    started_at            timestamptz,
    completed_at          timestamptz,
    error_message         text,
    details               jsonb NOT NULL DEFAULT '{}'::jsonb
                          CHECK (jsonb_typeof(details) = 'object'),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT processing_jobs_anchor_required CHECK (
        project_id IS NOT NULL
        OR project_document_id IS NOT NULL
        OR guideline_document_id IS NOT NULL
    ),
    CONSTRAINT processing_jobs_attempts_within_limit CHECK (attempts <= max_attempts),
    CONSTRAINT processing_jobs_failure_reason CHECK (
        status <> 'failed' OR (error_message IS NOT NULL AND length(btrim(error_message)) > 0)
    ),
    CONSTRAINT processing_jobs_completion_order CHECK (
        completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at
    )
);

CREATE INDEX processing_jobs_status_idx ON processing_jobs (status, created_at);
CREATE INDEX processing_jobs_project_idx ON processing_jobs (project_id, created_at DESC);
CREATE INDEX processing_jobs_document_idx ON processing_jobs (project_document_id, created_at DESC);
CREATE INDEX processing_jobs_guideline_idx ON processing_jobs (guideline_document_id, created_at DESC);

CREATE TRIGGER processing_jobs_touch_updated_at
    BEFORE UPDATE ON processing_jobs
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

GRANT SELECT, INSERT, UPDATE, DELETE ON processing_jobs TO sw_app;

ALTER TABLE processing_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE processing_jobs FORCE ROW LEVEL SECURITY;

-- Visibility follows the anchor record. The nested reads are themselves
-- filtered by RLS, so an out-of-scope project hides its jobs automatically.
CREATE POLICY processing_jobs_select ON processing_jobs FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR (project_id IS NOT NULL AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
        OR (
            project_document_id IS NOT NULL
            AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
        )
        OR (
            guideline_document_id IS NOT NULL
            AND EXISTS (
                SELECT 1 FROM guideline_documents gd WHERE gd.id = guideline_document_id
            )
        )
    );

CREATE POLICY processing_jobs_insert ON processing_jobs FOR INSERT TO sw_app
    WITH CHECK (
        app.can_write()
        AND requested_by = app.current_user_id()
        AND (
            (project_id IS NOT NULL AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
            OR (
                project_document_id IS NOT NULL
                AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
            )
        )
    );

CREATE POLICY processing_jobs_update ON processing_jobs FOR UPDATE TO sw_app
    USING (
        app.is_admin()
        OR (project_id IS NOT NULL AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
        OR (
            project_document_id IS NOT NULL
            AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
        )
    )
    WITH CHECK (
        app.is_admin()
        OR (project_id IS NOT NULL AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
        OR (
            project_document_id IS NOT NULL
            AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
        )
    );
