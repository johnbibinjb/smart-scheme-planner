-- 0007 down — remove policies, disable RLS, drop helpers and the runtime role.

DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT schemaname, tablename, policyname
          FROM pg_policies
         WHERE schemaname = 'public'
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS %I ON %I.%I', r.policyname, r.schemaname, r.tablename);
    END LOOP;
END;
$$;

DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT c.relname
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relrowsecurity
    LOOP
        EXECUTE format('ALTER TABLE public.%I NO FORCE ROW LEVEL SECURITY', r.relname);
        EXECUTE format('ALTER TABLE public.%I DISABLE ROW LEVEL SECURITY', r.relname);
    END LOOP;
END;
$$;

DROP FUNCTION IF EXISTS app.scope_covers(uuid, uuid, uuid);
DROP FUNCTION IF EXISTS app.write_context();
DROP FUNCTION IF EXISTS app.env();
DROP FUNCTION IF EXISTS app.can_write();
DROP FUNCTION IF EXISTS app.is_admin();
DROP FUNCTION IF EXISTS app.is_authenticated();
DROP FUNCTION IF EXISTS app.has_role(text);
DROP FUNCTION IF EXISTS app.current_user_id();

REVOKE ALL ON SCHEMA public, app FROM sw_app;
DROP OWNED BY sw_app;
DROP ROLE IF EXISTS sw_app;
