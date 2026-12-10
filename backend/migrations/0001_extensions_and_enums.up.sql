-- 0001 — Extensions, schema, shared trigger function, enum domains
-- Reversible: 0001_extensions_and_enums.down.sql
--
-- No contrib extensions are used: the deployed database may not provide
-- citext/btree_gist/pgcrypto. gen_random_uuid() is core since PostgreSQL 13.

CREATE SCHEMA IF NOT EXISTS app;

CREATE OR REPLACE FUNCTION app.touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION app.touch_updated_at() IS
    'Shared BEFORE UPDATE trigger: stamps updated_at. Never used to alter business state.';

CREATE TYPE verification_status AS ENUM (
    'draft',
    'pending_verification',
    'verified',
    'superseded',
    'rejected'
);

CREATE TYPE govt_level AS ENUM ('central', 'state', 'district', 'block', 'panchayat');

CREATE TYPE scheme_level AS ENUM ('central', 'state', 'district_fund', 'special_purpose_fund');

CREATE TYPE role_code AS ENUM (
    'admin',
    'district_officer',
    'block_officer',
    'panchayat_officer',
    'auditor'
);

CREATE TYPE scope_type AS ENUM ('global', 'district', 'block', 'panchayat');

CREATE TYPE project_status AS ENUM (
    'draft',
    'planning',
    'compliance_review',
    'roadmap_ready',
    'archived'
);

CREATE TYPE rule_category AS ENUM (
    'eligibility',
    'financial',
    'activity_permitted',
    'activity_prohibited',
    'documentation',
    'approval',
    'timeline',
    'beneficiary'
);

CREATE TYPE check_status AS ENUM ('PASS', 'FAIL', 'PENDING');

CREATE TYPE run_status AS ENUM ('queued', 'running', 'completed', 'failed', 'needs_review');

CREATE TYPE evidence_sufficiency AS ENUM ('sufficient', 'partial', 'insufficient');

CREATE TYPE upload_status AS ENUM (
    'uploaded',
    'validating',
    'extracting',
    'extracted',
    'failed',
    'quarantined'
);

CREATE TYPE extraction_method AS ENUM ('text_layer', 'ocr');

CREATE TYPE fact_status AS ENUM ('extracted', 'confirmed', 'corrected', 'rejected');

CREATE TYPE convergence_outcome AS ENUM (
    'permitted',
    'restricted',
    'prohibited',
    'insufficient_evidence'
);

CREATE TYPE missing_item_type AS ENUM ('document', 'approval', 'financial', 'evidence', 'data');
