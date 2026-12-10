-- 0003 down — reverse dependency order.

DROP TABLE IF EXISTS scheme_timeline_stages;
DROP TABLE IF EXISTS convergence_rules;
DROP TABLE IF EXISTS required_documents;
DROP TABLE IF EXISTS scheme_authorities;
DROP TABLE IF EXISTS authorities;
DROP TABLE IF EXISTS funding_conditions;
DROP TABLE IF EXISTS restrictions;
DROP TABLE IF EXISTS permitted_activities;
DROP TABLE IF EXISTS eligibility_criteria;
DROP TABLE IF EXISTS scheme_category_links;
DROP TABLE IF EXISTS scheme_categories;
DROP TABLE IF EXISTS document_chunks;
DROP TABLE IF EXISTS guideline_clauses;
DROP TABLE IF EXISTS guideline_documents;
DROP TABLE IF EXISTS scheme_versions;
-- Function last: its trigger lives on scheme_versions.
DROP FUNCTION IF EXISTS app.check_scheme_version_supersede();
DROP TABLE IF EXISTS schemes;
DROP TABLE IF EXISTS source_records;
