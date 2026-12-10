-- 0007 — Row Level Security: roles, helper functions, policies
-- Reversible: 0007_rls.down.sql
--
-- Defence in depth. The service layer authorizes first; these policies ensure a
-- repository mistake cannot become a cross-district data leak, and that a
-- check_result cannot be written outside the evaluator context.
--
-- Exception, deliberate and documented (docs/database/rls.md §1): roles and
-- user_roles are NOT FORCEd, because the SECURITY DEFINER helpers must read them
-- to evaluate every other policy. FORCE is applied to all other 48 tables.

-- ---------------------------------------------------------------------------
-- Runtime role
-- ---------------------------------------------------------------------------

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sw_app') THEN
        CREATE ROLE sw_app NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
    END IF;
END;
$$;

ALTER ROLE sw_app NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;

GRANT USAGE ON SCHEMA public, app TO sw_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO sw_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sw_app;

-- check_results: the evaluator may insert; nobody may mutate or delete a result.
REVOKE INSERT, UPDATE, DELETE ON check_results FROM sw_app;
GRANT INSERT ON check_results TO sw_app;
REVOKE UPDATE, DELETE ON assessment_runs FROM sw_app;
GRANT UPDATE (status, completed_at, failure_reason, evidence_sufficiency) ON assessment_runs TO sw_app;
REVOKE UPDATE, DELETE ON assessment_missing_items FROM sw_app;

-- extracted facts: an officer may only review, never rewrite extraction metadata.
REVOKE UPDATE ON extracted_facts FROM sw_app;
GRANT UPDATE (status, reviewed_by, reviewed_at, reviewer_note) ON extracted_facts TO sw_app;

-- audit trail is append-only even for the runtime role.
REVOKE UPDATE, DELETE ON audit_events FROM sw_app;
GRANT INSERT ON audit_events TO sw_app;

REVOKE DELETE ON reports FROM sw_app;

-- ---------------------------------------------------------------------------
-- Helper functions (exit criteria: fail closed when identity is unset)
-- ---------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION app.current_user_id()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SET search_path = public, pg_temp
AS $$
DECLARE
    claim text;
    supabase_uid uuid;
BEGIN
    claim := nullif(current_setting('app.user_id', true), '');
    IF claim IS NOT NULL THEN
        RETURN claim::uuid;
    END IF;
    -- Supabase path: only reached when the request comes through PostgREST or
    -- the backend did not inject a claim. Guarded so plain PostgreSQL works.
    IF to_regprocedure('auth.uid()') IS NOT NULL THEN
        EXECUTE 'select auth.uid()' INTO supabase_uid;
        RETURN supabase_uid;
    END IF;
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION app.has_role(p_role_code text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
          FROM user_roles ur
          JOIN roles r ON r.id = ur.role_id
         WHERE ur.user_id = app.current_user_id()
           AND r.code::text = p_role_code
    );
$$;

CREATE OR REPLACE FUNCTION app.is_authenticated()
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
    SELECT app.current_user_id() IS NOT NULL;
$$;

CREATE OR REPLACE FUNCTION app.is_admin()
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
    SELECT app.has_role('admin');
$$;

CREATE OR REPLACE FUNCTION app.can_write()
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
    SELECT app.has_role('admin')
        OR app.has_role('district_officer')
        OR app.has_role('block_officer')
        OR app.has_role('panchayat_officer');
$$;

CREATE OR REPLACE FUNCTION app.env()
RETURNS text
LANGUAGE sql
STABLE
AS $$
    SELECT coalesce(nullif(current_setting('app.env', true), ''), 'production');
$$;

CREATE OR REPLACE FUNCTION app.write_context()
RETURNS text
LANGUAGE sql
STABLE
AS $$
    SELECT coalesce(nullif(current_setting('app.write_context', true), ''), 'request');
$$;

CREATE OR REPLACE FUNCTION app.scope_covers(
    p_district_id uuid,
    p_block_id uuid,
    p_panchayat_id uuid
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
          FROM user_roles ur
         WHERE ur.user_id = app.current_user_id()
           AND (
                ur.scope_type = 'global'
             OR (ur.scope_type = 'district'  AND p_district_id IS NOT NULL AND ur.district_id = p_district_id)
             OR (ur.scope_type = 'block'     AND p_block_id IS NOT NULL    AND ur.block_id = p_block_id)
             OR (ur.scope_type = 'panchayat' AND p_panchayat_id IS NOT NULL AND ur.panchayat_id = p_panchayat_id)
           )
    );
$$;

REVOKE ALL ON FUNCTION app.current_user_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.has_role(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.is_authenticated() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.is_admin() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.can_write() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.env() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.write_context() FROM PUBLIC;
REVOKE ALL ON FUNCTION app.scope_covers(uuid, uuid, uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION app.current_user_id() TO sw_app;
GRANT EXECUTE ON FUNCTION app.has_role(text) TO sw_app;
GRANT EXECUTE ON FUNCTION app.is_authenticated() TO sw_app;
GRANT EXECUTE ON FUNCTION app.is_admin() TO sw_app;
GRANT EXECUTE ON FUNCTION app.can_write() TO sw_app;
GRANT EXECUTE ON FUNCTION app.env() TO sw_app;
GRANT EXECUTE ON FUNCTION app.write_context() TO sw_app;
GRANT EXECUTE ON FUNCTION app.scope_covers(uuid, uuid, uuid) TO sw_app;

-- ---------------------------------------------------------------------------
-- Enable RLS
-- ---------------------------------------------------------------------------

DO $$
DECLARE
    t text;
    tables text[] := ARRAY[
        'departments', 'districts', 'blocks', 'panchayats', 'users', 'roles',
        'user_roles', 'officer_profiles',
        'source_records', 'schemes', 'scheme_versions', 'guideline_documents',
        'guideline_clauses', 'document_chunks', 'scheme_categories',
        'scheme_category_links', 'eligibility_criteria', 'permitted_activities',
        'restrictions', 'funding_conditions', 'authorities', 'scheme_authorities',
        'required_documents', 'convergence_rules', 'scheme_timeline_stages',
        'projects', 'project_locations', 'project_objectives', 'project_budgets',
        'project_activities', 'project_status_history', 'project_documents',
        'document_pages', 'extracted_facts',
        'rule_sets', 'rules', 'assessment_runs', 'check_results',
        'assessment_missing_items', 'officer_reviews',
        'planning_runs', 'recommendations', 'recommendation_citations',
        'comparisons', 'comparison_items', 'convergence_assessments',
        'roadmaps', 'roadmap_stages', 'reports', 'audit_events'
    ];
BEGIN
    FOREACH t IN ARRAY tables LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', t);
    END LOOP;
END;
$$;

-- Documented exception: SECURITY DEFINER helpers read these two tables while
-- evaluating every other policy; FORCE would make those reads recurse.
ALTER TABLE roles NO FORCE ROW LEVEL SECURITY;
ALTER TABLE user_roles NO FORCE ROW LEVEL SECURITY;

-- ---------------------------------------------------------------------------
-- Reference data
-- ---------------------------------------------------------------------------

CREATE POLICY departments_read ON departments FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY departments_admin_write ON departments FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY districts_read ON districts FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY districts_admin_write ON districts FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY blocks_read ON blocks FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY blocks_admin_write ON blocks FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY panchayats_read ON panchayats FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY panchayats_admin_write ON panchayats FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY users_read_self_or_admin ON users FOR SELECT TO sw_app
    USING (app.is_admin() OR id = app.current_user_id());
CREATE POLICY users_update_self_or_admin ON users FOR UPDATE TO sw_app
    USING (app.is_admin() OR id = app.current_user_id())
    WITH CHECK (app.is_admin() OR id = app.current_user_id());
CREATE POLICY users_insert_admin ON users FOR INSERT TO sw_app
    WITH CHECK (app.is_admin());

CREATE POLICY roles_read ON roles FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY roles_admin_write ON roles FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY user_roles_read_self_or_admin ON user_roles FOR SELECT TO sw_app
    USING (app.is_admin() OR user_id = app.current_user_id());
CREATE POLICY user_roles_admin_write ON user_roles FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY officer_profiles_read_self_or_admin ON officer_profiles FOR SELECT TO sw_app
    USING (app.is_admin() OR user_id = app.current_user_id());
CREATE POLICY officer_profiles_update_self_or_admin ON officer_profiles FOR UPDATE TO sw_app
    USING (app.is_admin() OR user_id = app.current_user_id())
    WITH CHECK (app.is_admin() OR user_id = app.current_user_id());
CREATE POLICY officer_profiles_insert_admin ON officer_profiles FOR INSERT TO sw_app
    WITH CHECK (app.is_admin());

CREATE POLICY authorities_read ON authorities FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY authorities_admin_write ON authorities FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY scheme_categories_read ON scheme_categories FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY scheme_categories_admin_write ON scheme_categories FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY schemes_read ON schemes FOR SELECT TO sw_app
    USING (app.is_authenticated());
CREATE POLICY schemes_admin_write ON schemes FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY scheme_category_links_read ON scheme_category_links FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM schemes s WHERE s.id = scheme_id));
CREATE POLICY scheme_category_links_admin_write ON scheme_category_links FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

-- ---------------------------------------------------------------------------
-- Sources and guideline documents (verified + non-synthetic only)
-- ---------------------------------------------------------------------------

CREATE POLICY source_records_read ON source_records FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR (app.is_authenticated() AND (NOT is_synthetic OR app.env() IN ('development', 'test')))
    );
CREATE POLICY source_records_admin_write ON source_records FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY guideline_documents_read ON guideline_documents FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR (
            app.is_authenticated()
            AND verification_status = 'verified'
            AND (NOT is_synthetic OR app.env() IN ('development', 'test'))
        )
    );
CREATE POLICY guideline_documents_admin_write ON guideline_documents FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY guideline_clauses_read ON guideline_clauses FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM guideline_documents d WHERE d.id = guideline_document_id));
CREATE POLICY guideline_clauses_admin_write ON guideline_clauses FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY document_chunks_read ON document_chunks FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM guideline_clauses c WHERE c.id = guideline_clause_id));
CREATE POLICY document_chunks_admin_write ON document_chunks FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY scheme_versions_read ON scheme_versions FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR (
            app.is_authenticated()
            AND verification_status = 'verified'
            AND (NOT is_synthetic OR app.env() IN ('development', 'test'))
        )
    );
CREATE POLICY scheme_versions_admin_write ON scheme_versions FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

-- Catalogue children inherit visibility from their scheme version: the nested
-- SELECT is itself filtered by scheme_versions_read, so a draft parent hides
-- its children without a second condition.
CREATE POLICY eligibility_criteria_read ON eligibility_criteria FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY eligibility_criteria_admin_write ON eligibility_criteria FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY permitted_activities_read ON permitted_activities FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY permitted_activities_admin_write ON permitted_activities FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY restrictions_read ON restrictions FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY restrictions_admin_write ON restrictions FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY funding_conditions_read ON funding_conditions FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY funding_conditions_admin_write ON funding_conditions FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY required_documents_read ON required_documents FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY required_documents_admin_write ON required_documents FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY scheme_authorities_read ON scheme_authorities FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY scheme_authorities_admin_write ON scheme_authorities FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY scheme_timeline_stages_read ON scheme_timeline_stages FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM scheme_versions sv WHERE sv.id = scheme_version_id));
CREATE POLICY scheme_timeline_stages_admin_write ON scheme_timeline_stages FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY convergence_rules_read ON convergence_rules FOR SELECT TO sw_app
    USING (
        EXISTS (SELECT 1 FROM scheme_versions a WHERE a.id = scheme_version_a_id)
        AND EXISTS (SELECT 1 FROM scheme_versions b WHERE b.id = scheme_version_b_id)
    );
CREATE POLICY convergence_rules_admin_write ON convergence_rules FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY rule_sets_read ON rule_sets FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR (
            app.is_authenticated()
            AND verification_status = 'verified'
            AND (NOT is_synthetic OR app.env() IN ('development', 'test'))
        )
    );
CREATE POLICY rule_sets_admin_write ON rule_sets FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

CREATE POLICY rules_read ON rules FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM rule_sets rs WHERE rs.id = rule_set_id));
CREATE POLICY rules_admin_write ON rules FOR ALL TO sw_app
    USING (app.is_admin()) WITH CHECK (app.is_admin());

-- ---------------------------------------------------------------------------
-- Projects and their satellites (scope based)
-- ---------------------------------------------------------------------------

CREATE POLICY projects_select ON projects FOR SELECT TO sw_app
    USING (
        app.is_authenticated()
        AND (app.is_admin() OR app.scope_covers(district_id, block_id, panchayat_id))
    );

CREATE POLICY projects_insert ON projects FOR INSERT TO sw_app
    WITH CHECK (
        app.can_write()
        AND created_by = app.current_user_id()
        AND app.scope_covers(district_id, block_id, panchayat_id)
    );

CREATE POLICY projects_update ON projects FOR UPDATE TO sw_app
    USING (app.can_write() AND app.scope_covers(district_id, block_id, panchayat_id))
    WITH CHECK (app.can_write() AND app.scope_covers(district_id, block_id, panchayat_id));

CREATE POLICY projects_delete ON projects FOR DELETE TO sw_app
    USING (app.is_admin());

CREATE POLICY project_locations_select ON project_locations FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_locations_write ON project_locations FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY project_objectives_select ON project_objectives FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_objectives_write ON project_objectives FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY project_budgets_select ON project_budgets FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_budgets_write ON project_budgets FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY project_activities_select ON project_activities FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_activities_write ON project_activities FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY project_status_history_select ON project_status_history FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_status_history_write ON project_status_history FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY project_documents_select ON project_documents FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY project_documents_insert ON project_documents FOR INSERT TO sw_app
    WITH CHECK (
        app.can_write()
        AND uploaded_by = app.current_user_id()
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY project_documents_update ON project_documents FOR UPDATE TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
-- Evidence attached to a project under review must not disappear; deletion is
-- only permitted while the project is still a draft.
CREATE POLICY project_documents_delete ON project_documents FOR DELETE TO sw_app
    USING (
        app.can_write()
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id AND p.status = 'draft')
    );

CREATE POLICY document_pages_select ON document_pages FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id));
CREATE POLICY document_pages_write ON document_pages FOR ALL TO sw_app
    USING (
        app.can_write()
        AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
    )
    WITH CHECK (
        app.can_write()
        AND EXISTS (SELECT 1 FROM project_documents d WHERE d.id = project_document_id)
    );

CREATE POLICY extracted_facts_select ON extracted_facts FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY extracted_facts_write ON extracted_facts FOR ALL TO sw_app
    USING (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.can_write() AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

-- ---------------------------------------------------------------------------
-- Assessment output: written only in the evaluator write context
-- ---------------------------------------------------------------------------

CREATE POLICY assessment_runs_select ON assessment_runs FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY assessment_runs_insert ON assessment_runs FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY assessment_runs_update ON assessment_runs FOR UPDATE TO sw_app
    USING (app.write_context() = 'evaluator' AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.write_context() = 'evaluator' AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY check_results_select ON check_results FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id));
CREATE POLICY check_results_insert ON check_results FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id)
    );

CREATE POLICY assessment_missing_items_select ON assessment_missing_items FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id));
CREATE POLICY assessment_missing_items_insert ON assessment_missing_items FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id)
    );

CREATE POLICY officer_reviews_select ON officer_reviews FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id));
CREATE POLICY officer_reviews_insert ON officer_reviews FOR INSERT TO sw_app
    WITH CHECK (
        reviewer_id = app.current_user_id()
        AND EXISTS (SELECT 1 FROM assessment_runs ar WHERE ar.id = assessment_run_id)
    );

-- ---------------------------------------------------------------------------
-- Planning output
-- ---------------------------------------------------------------------------

CREATE POLICY planning_runs_select ON planning_runs FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY planning_runs_insert ON planning_runs FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY planning_runs_update ON planning_runs FOR UPDATE TO sw_app
    USING (app.write_context() = 'evaluator' AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id))
    WITH CHECK (app.write_context() = 'evaluator' AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY recommendations_select ON recommendations FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM planning_runs pr WHERE pr.id = planning_run_id));
CREATE POLICY recommendations_insert ON recommendations FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM planning_runs pr WHERE pr.id = planning_run_id)
    );

CREATE POLICY recommendation_citations_select ON recommendation_citations FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM recommendations r WHERE r.id = recommendation_id));
CREATE POLICY recommendation_citations_insert ON recommendation_citations FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM recommendations r WHERE r.id = recommendation_id)
    );

CREATE POLICY comparisons_select ON comparisons FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY comparisons_insert ON comparisons FOR INSERT TO sw_app
    WITH CHECK (
        created_by = app.current_user_id()
        AND app.can_write()
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY comparisons_update ON comparisons FOR UPDATE TO sw_app
    USING (created_by = app.current_user_id() OR app.is_admin())
    WITH CHECK (created_by = app.current_user_id() OR app.is_admin());
CREATE POLICY comparisons_delete ON comparisons FOR DELETE TO sw_app
    USING (created_by = app.current_user_id() OR app.is_admin());

CREATE POLICY comparison_items_select ON comparison_items FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM comparisons c WHERE c.id = comparison_id));
CREATE POLICY comparison_items_write ON comparison_items FOR ALL TO sw_app
    USING (EXISTS (SELECT 1 FROM comparisons c WHERE c.id = comparison_id))
    WITH CHECK (EXISTS (SELECT 1 FROM comparisons c WHERE c.id = comparison_id));

CREATE POLICY convergence_assessments_select ON convergence_assessments FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY convergence_assessments_insert ON convergence_assessments FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );

CREATE POLICY roadmaps_select ON roadmaps FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY roadmaps_insert ON roadmaps FOR INSERT TO sw_app
    WITH CHECK (
        app.write_context() = 'evaluator'
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY roadmaps_update ON roadmaps FOR UPDATE TO sw_app
    USING (
        (app.write_context() = 'evaluator' OR created_by = app.current_user_id())
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    )
    WITH CHECK (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));

CREATE POLICY roadmap_stages_select ON roadmap_stages FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM roadmaps r WHERE r.id = roadmap_id));
CREATE POLICY roadmap_stages_write ON roadmap_stages FOR ALL TO sw_app
    USING (
        (app.write_context() = 'evaluator' OR EXISTS (
            SELECT 1 FROM roadmaps r WHERE r.id = roadmap_id AND r.created_by = app.current_user_id()
        ))
        AND EXISTS (SELECT 1 FROM roadmaps r WHERE r.id = roadmap_id)
    )
    WITH CHECK (EXISTS (SELECT 1 FROM roadmaps r WHERE r.id = roadmap_id));

-- ---------------------------------------------------------------------------
-- Reports and audit
-- ---------------------------------------------------------------------------

CREATE POLICY reports_select ON reports FOR SELECT TO sw_app
    USING (EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id));
CREATE POLICY reports_insert ON reports FOR INSERT TO sw_app
    WITH CHECK (
        generated_by = app.current_user_id()
        AND app.can_write()
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    );
CREATE POLICY reports_update ON reports FOR UPDATE TO sw_app
    USING (
        status = 'draft'
        AND (generated_by = app.current_user_id() OR app.is_admin())
        AND EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id)
    )
    WITH CHECK (status IN ('draft', 'issued'));

CREATE POLICY audit_events_select ON audit_events FOR SELECT TO sw_app
    USING (app.is_admin() OR app.has_role('auditor'));
CREATE POLICY audit_events_insert ON audit_events FOR INSERT TO sw_app
    WITH CHECK (
        actor_user_id IS NULL OR actor_user_id = app.current_user_id()
    );
