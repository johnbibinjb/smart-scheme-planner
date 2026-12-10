-- 0004 — Projects, uploaded documents, extracted facts
-- Reversible: 0004_projects_and_documents.down.sql

CREATE TABLE projects (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code            text NOT NULL UNIQUE,
    title           text NOT NULL CHECK (length(btrim(title)) > 0),
    objective_text  text,
    department_id   uuid REFERENCES departments(id),
    district_id     uuid NOT NULL REFERENCES districts(id),
    block_id        uuid REFERENCES blocks(id),
    panchayat_id    uuid REFERENCES panchayats(id),
    status          project_status NOT NULL DEFAULT 'draft',
    estimated_cost  numeric(14,2) CHECK (estimated_cost IS NULL OR estimated_cost >= 0),
    fiscal_year     text,
    created_by      uuid NOT NULL REFERENCES users(id),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX projects_district_idx ON projects (district_id);
CREATE INDEX projects_scope_idx ON projects (district_id, block_id, panchayat_id);
CREATE INDEX projects_created_by_idx ON projects (created_by);

CREATE TRIGGER projects_touch_updated_at
    BEFORE UPDATE ON projects
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE project_locations (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id     uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    latitude       numeric(9,6) CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    longitude      numeric(9,6) CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
    location_type  text,
    address        text,
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX project_locations_project_idx ON project_locations (project_id);

CREATE TABLE project_objectives (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id  uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    statement   text NOT NULL CHECK (length(btrim(statement)) > 0),
    sequence    smallint NOT NULL DEFAULT 1 CHECK (sequence > 0),
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT project_objectives_unique UNIQUE (project_id, sequence)
);

CREATE TABLE project_budgets (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id            uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    component             text NOT NULL,
    amount                numeric(14,2) NOT NULL CHECK (amount >= 0),
    funding_source_hint   text,
    fiscal_year           text,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX project_budgets_project_idx ON project_budgets (project_id);

CREATE TRIGGER project_budgets_touch_updated_at
    BEFORE UPDATE ON project_budgets
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE project_activities (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    activity_code   text,
    description     text NOT NULL,
    quantity        numeric(12,2) CHECK (quantity IS NULL OR quantity > 0),
    unit            text,
    estimated_cost  numeric(14,2) CHECK (estimated_cost IS NULL OR estimated_cost >= 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX project_activities_project_idx ON project_activities (project_id);

CREATE TRIGGER project_activities_touch_updated_at
    BEFORE UPDATE ON project_activities
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE project_status_history (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id   uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    from_status  project_status,
    to_status    project_status NOT NULL,
    changed_by   uuid REFERENCES users(id),
    changed_at   timestamptz NOT NULL DEFAULT now(),
    note         text
);

CREATE INDEX project_status_history_project_idx ON project_status_history (project_id, changed_at DESC);

CREATE TABLE project_documents (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id         uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    document_type      text NOT NULL
                       CHECK (document_type IN ('dpr', 'estimate', 'administrative_approval',
                                                'land_record', 'beneficiary_list', 'other')),
    original_filename  text NOT NULL CHECK (length(btrim(original_filename)) > 0),
    mime_type          text NOT NULL,
    detected_mime_type text,
    size_bytes         bigint NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 26214400),
    checksum_sha256    text NOT NULL CHECK (checksum_sha256 ~ '^[0-9a-f]{64}$'),
    storage_path       text NOT NULL,
    page_count         integer CHECK (page_count IS NULL OR page_count > 0),
    upload_status      upload_status NOT NULL DEFAULT 'uploaded',
    ocr_used           boolean NOT NULL DEFAULT false,
    failure_reason     text,
    uploaded_by        uuid NOT NULL REFERENCES users(id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT project_documents_unique_checksum UNIQUE (project_id, checksum_sha256),
    CONSTRAINT project_documents_failure_reason CHECK (
        upload_status NOT IN ('failed', 'quarantined') OR failure_reason IS NOT NULL
    )
);

CREATE INDEX project_documents_project_idx ON project_documents (project_id);
CREATE INDEX project_documents_checksum_idx ON project_documents (checksum_sha256);

CREATE TRIGGER project_documents_touch_updated_at
    BEFORE UPDATE ON project_documents
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE document_pages (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_document_id uuid NOT NULL REFERENCES project_documents(id) ON DELETE CASCADE,
    page_no             integer NOT NULL CHECK (page_no > 0),
    text                text,
    extraction_method   extraction_method NOT NULL,
    ocr_confidence      numeric(5,4) CHECK (ocr_confidence IS NULL OR ocr_confidence BETWEEN 0 AND 1),
    width_px            integer CHECK (width_px IS NULL OR width_px > 0),
    height_px           integer CHECK (height_px IS NULL OR height_px > 0),
    created_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_pages_unique UNIQUE (project_document_id, page_no),
    CONSTRAINT document_pages_ocr_confidence_only_for_ocr CHECK (
        ocr_confidence IS NULL OR extraction_method = 'ocr'
    )
);

CREATE TABLE extracted_facts (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    project_document_id uuid REFERENCES project_documents(id) ON DELETE CASCADE,
    document_page_id    uuid REFERENCES document_pages(id) ON DELETE SET NULL,
    field_key           text NOT NULL CHECK (field_key ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$'),
    value_text          text,
    value_num           numeric(18,4),
    value_bool          boolean,
    value_date          date,
    value_json          jsonb,
    confidence          numeric(5,4) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    extraction_model    text,
    prompt_version      text,
    status              fact_status NOT NULL DEFAULT 'extracted',
    reviewed_by         uuid REFERENCES users(id),
    reviewed_at         timestamptz,
    reviewer_note       text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT extracted_facts_exactly_one_value CHECK (
        (value_text IS NOT NULL)::int + (value_num IS NOT NULL)::int
        + (value_bool IS NOT NULL)::int + (value_date IS NOT NULL)::int
        + (value_json IS NOT NULL)::int = 1
    ),
    CONSTRAINT extracted_facts_review_audit CHECK (
        status NOT IN ('confirmed', 'corrected') OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    ),
    CONSTRAINT extracted_facts_correction_note CHECK (
        status <> 'corrected' OR (reviewer_note IS NOT NULL AND length(btrim(reviewer_note)) > 0)
    )
);

CREATE INDEX extracted_facts_project_field_idx ON extracted_facts (project_id, field_key);
CREATE INDEX extracted_facts_document_idx ON extracted_facts (project_document_id);

CREATE TRIGGER extracted_facts_touch_updated_at
    BEFORE UPDATE ON extracted_facts
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();
