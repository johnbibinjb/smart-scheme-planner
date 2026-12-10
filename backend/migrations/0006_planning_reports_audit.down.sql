-- 0006 down — reverse dependency order.

DROP TRIGGER IF EXISTS audit_events_append_only ON audit_events;
DROP FUNCTION IF EXISTS app.guard_audit_append_only();
DROP TABLE IF EXISTS audit_events;
DROP TRIGGER IF EXISTS reports_immutable_when_issued ON reports;
DROP FUNCTION IF EXISTS app.guard_issued_report();
DROP TABLE IF EXISTS reports;
DROP TABLE IF EXISTS roadmap_stages;
DROP TABLE IF EXISTS roadmaps;
DROP TABLE IF EXISTS convergence_assessments;
DROP TABLE IF EXISTS comparison_items;
DROP TABLE IF EXISTS comparisons;
DROP TABLE IF EXISTS recommendation_citations;
DROP TABLE IF EXISTS recommendations;
DROP TABLE IF EXISTS planning_runs;
