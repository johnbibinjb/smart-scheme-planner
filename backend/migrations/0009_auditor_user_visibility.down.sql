-- 0009 down — restore self-or-admin user visibility.
DROP POLICY IF EXISTS users_read_self_admin_or_auditor ON users;

CREATE POLICY users_read_self_or_admin ON users FOR SELECT TO sw_app
    USING (app.is_admin() OR id = app.current_user_id());
