-- 0005 down — reverse dependency order.

DROP TABLE IF EXISTS officer_reviews;
DROP TABLE IF EXISTS assessment_missing_items;
DROP TABLE IF EXISTS check_results;
DROP TABLE IF EXISTS assessment_runs;
ALTER TABLE IF EXISTS eligibility_criteria DROP CONSTRAINT IF EXISTS eligibility_criteria_rule_fk;
DROP TABLE IF EXISTS rules;
DROP TABLE IF EXISTS rule_sets;
-- Function last: its trigger lives on rule_sets.
DROP FUNCTION IF EXISTS app.check_rule_set_overlap();
