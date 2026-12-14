-- 0009 — Auditors may read officer display identity
-- Reversible: 0009_auditor_user_visibility.down.sql
--
-- Project and assessment responses include the name of the officer who created
-- or reviewed the record. An auditor holds a global read-only role, so the
-- original self-or-admin users policy made those joins return NULL and the
-- response failed. Auditors remain read-only; this only widens SELECT.

DROP POLICY IF EXISTS users_read_self_or_admin ON users;

CREATE POLICY users_read_self_admin_or_auditor ON users FOR SELECT TO sw_app
    USING (
        app.is_admin()
        OR app.has_role('auditor')
        OR id = app.current_user_id()
    );
