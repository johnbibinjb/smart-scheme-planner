"""RLS behaviour (T1–T13 of docs/database/rls.md), run as a non-superuser role."""

from __future__ import annotations

from uuid import UUID

import psycopg
import pytest
from psycopg import errors

from conftest import (
    ASSESSMENT_RUN,
    PROJECT_DOC,
    PROJECT_DOC_DRAFT,
    PROJECT_KK,
    PROJECT_KK_DRAFT,
    PROJECT_TVL,
    RULE,
    SV_DRAFT,
    SV_VERIFIED,
    USER_ADMIN,
    USER_AUDITOR,
    USER_BLOCK_TVL,
    USER_DISTRICT,
    USER_PANCHAYAT_KK,
    act_as,
)

DISTRICT_TVL = UUID("22222222-2222-2222-2222-000000000002")


def _ids(rows) -> set[UUID]:
    return {row[0] for row in rows}


@pytest.mark.db
def test_t1_district_officer_sees_only_own_district(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    visible = _ids(app.execute("select id from projects").fetchall())
    assert visible == {UUID(PROJECT_KK), UUID(PROJECT_KK_DRAFT)}


@pytest.mark.db
def test_t2_block_officer_cannot_see_other_district(app: psycopg.Connection) -> None:
    act_as(app, USER_BLOCK_TVL)
    visible = _ids(app.execute("select id from projects").fetchall())
    assert visible == {UUID(PROJECT_TVL)}


@pytest.mark.db
def test_t3_insert_outside_scope_is_rejected(app: psycopg.Connection) -> None:
    act_as(app, USER_PANCHAYAT_KK)
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute(
                """
                insert into projects (code, title, district_id, block_id, panchayat_id, created_by)
                values ('OUT/OF/SCOPE/001', 'Out of scope', %s, %s, %s, %s)
                """,
                (
                    str(DISTRICT_TVL),
                    "33333333-3333-3333-3333-000000000002",
                    "44444444-4444-4444-4444-000000000002",
                    USER_PANCHAYAT_KK,
                ),
            )


@pytest.mark.db
def test_t4_audit_is_invisible_to_officers_and_read_only(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    app.execute("insert into audit_events (actor_user_id, action) values (%s, 'auth.session_started')", (USER_DISTRICT,))
    assert app.execute("select count(*) from audit_events").fetchone()[0] == 0

    act_as(app, USER_AUDITOR)
    assert app.execute("select count(*) from audit_events").fetchone()[0] == 1

    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute("update audit_events set action = 'tampered'")


@pytest.mark.db
def test_t5_no_identity_reads_nothing(app: psycopg.Connection) -> None:
    assert app.execute("select count(*) from projects").fetchone()[0] == 0
    assert app.execute("select count(*) from scheme_versions").fetchone()[0] == 0
    assert app.execute("select count(*) from audit_events").fetchone()[0] == 0


@pytest.mark.db
def test_t6_officer_cannot_write_check_results_outside_evaluator_context(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    sql = """
        insert into check_results (assessment_run_id, rule_id, status, reason)
        values (%s, %s, 'PASS', 'officer should not be able to write this')
    """
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute(sql, (ASSESSMENT_RUN, RULE))

    act_as(app, USER_DISTRICT, write_context="evaluator")
    with app.transaction():
        app.execute(sql, (ASSESSMENT_RUN, RULE))
    assert app.execute("select count(*) from check_results").fetchone()[0] == 1

    # Even in the evaluator context, results are immutable to the runtime role.
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute("update check_results set status = 'FAIL'")


@pytest.mark.db
def test_t7_auditor_has_read_only_access(app: psycopg.Connection) -> None:
    act_as(app, USER_AUDITOR)
    assert app.execute("select count(*) from projects").fetchone()[0] > 0
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute(
                """
                insert into projects (code, title, district_id, created_by)
                values ('AUD/001', 'Auditor write attempt', %s, %s)
                """,
                (str(DISTRICT_TVL), USER_AUDITOR),
            )


@pytest.mark.db
def test_t8_non_admin_cannot_publish_catalogue(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute(
                """
                insert into rule_sets (scheme_version_id, name, effective_from)
                values (%s, 'Officer-authored rule set', '2027-01-01')
                """,
                (SV_VERIFIED,),
            )


@pytest.mark.db
def test_t9_unverified_and_synthetic_visibility(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT, env="production")
    visible = _ids(app.execute("select id from scheme_versions").fetchall())
    assert visible == set(), "synthetic catalogue must not be visible in production"

    act_as(app, USER_DISTRICT, env="test")
    visible = _ids(app.execute("select id from scheme_versions").fetchall())
    assert UUID(SV_VERIFIED) in visible
    assert UUID(SV_DRAFT) not in visible, "draft versions are not visible to officers"


@pytest.mark.db
def test_t10_privilege_escalation_is_blocked(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute("set role postgres")

    # The runtime role must never carry BYPASSRLS, or every policy above is moot.
    bypass = app.execute(
        "select rolbypassrls, rolsuper from pg_roles where rolname = current_user"
    ).fetchone()
    assert bypass == (False, False), bypass


@pytest.mark.db
def test_t11_table_without_policy_returns_zero_rows(
    app: psycopg.Connection, admin_url: str, migrated: str
) -> None:
    with psycopg.connect(admin_url, autocommit=True) as setup:
        setup.execute("drop table if exists public.no_policy_probe")
        setup.execute("create table public.no_policy_probe (id integer)")
        setup.execute("alter table public.no_policy_probe enable row level security")
        setup.execute("alter table public.no_policy_probe force row level security")
        setup.execute("grant select on public.no_policy_probe to sw_app")
        setup.execute("insert into public.no_policy_probe values (1)")
    try:
        act_as(app, USER_DISTRICT)
        assert app.execute("select count(*) from public.no_policy_probe").fetchone()[0] == 0
        # Release the AccessShareLock before DDL from another session, otherwise
        # the teardown DROP TABLE waits on this idle-in-transaction session.
        app.rollback()
    finally:
        with psycopg.connect(admin_url, autocommit=True) as teardown:
            teardown.execute("drop table if exists public.no_policy_probe")


@pytest.mark.db
def test_t12_evidence_deletion_only_while_project_is_draft(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT)
    assert app.execute(
        "delete from project_documents where id = %s returning id", (PROJECT_DOC,)
    ).fetchall() == []
    assert app.execute(
        "delete from project_documents where id = %s returning id", (PROJECT_DOC_DRAFT,)
    ).fetchall() != []


@pytest.mark.db
def test_officer_review_records_identity_and_cannot_rewrite_results(app: psycopg.Connection) -> None:
    act_as(app, USER_DISTRICT, write_context="evaluator")
    with app.transaction():
        app.execute(
            """
            insert into check_results (assessment_run_id, rule_id, status, reason)
            values (%s, %s, 'PENDING', 'missing DPR page 12')
            """,
            (ASSESSMENT_RUN, RULE),
        )

    act_as(app, USER_DISTRICT)
    with app.transaction():
        app.execute(
            """
            insert into officer_reviews (assessment_run_id, reviewer_id, note, disagrees_with_result)
            values (%s, %s, 'Design estimate attached separately', true)
            """,
            (ASSESSMENT_RUN, USER_DISTRICT),
        )

    with pytest.raises(errors.InsufficientPrivilege):
        with app.transaction():
            app.execute(
                """
                insert into officer_reviews (assessment_run_id, reviewer_id, note)
                values (%s, %s, 'impersonation attempt')
                """,
                (ASSESSMENT_RUN, USER_ADMIN),
            )
