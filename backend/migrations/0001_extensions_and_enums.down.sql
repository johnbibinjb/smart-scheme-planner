-- 0001 down — drop every enum created by 0001 and the shared schema.
-- app schema is dropped CASCADE because later migrations create helper
-- functions in it; 0007 down removes those first, but CASCADE keeps the
-- rollback safe if someone runs --all.

DROP TYPE IF EXISTS missing_item_type;
DROP TYPE IF EXISTS convergence_outcome;
DROP TYPE IF EXISTS fact_status;
DROP TYPE IF EXISTS extraction_method;
DROP TYPE IF EXISTS upload_status;
DROP TYPE IF EXISTS evidence_sufficiency;
DROP TYPE IF EXISTS run_status;
DROP TYPE IF EXISTS check_status;
DROP TYPE IF EXISTS rule_category;
DROP TYPE IF EXISTS project_status;
DROP TYPE IF EXISTS scope_type;
DROP TYPE IF EXISTS role_code;
DROP TYPE IF EXISTS scheme_level;
DROP TYPE IF EXISTS govt_level;
DROP TYPE IF EXISTS verification_status;

DROP SCHEMA IF EXISTS app CASCADE;
