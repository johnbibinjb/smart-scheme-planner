"""Migrations apply cleanly, in order, and reverse without residue."""

from __future__ import annotations

import psycopg
import pytest

from migrations import runner

EXPECTED_TABLES = {
    "departments",
    "districts",
    "blocks",
    "panchayats",
    "users",
    "roles",
    "user_roles",
    "officer_profiles",
    "source_records",
    "schemes",
    "scheme_versions",
    "guideline_documents",
    "guideline_clauses",
    "document_chunks",
    "scheme_categories",
    "scheme_category_links",
    "eligibility_criteria",
    "permitted_activities",
    "restrictions",
    "funding_conditions",
    "authorities",
    "scheme_authorities",
    "required_documents",
    "convergence_rules",
    "scheme_timeline_stages",
    "projects",
    "project_locations",
    "project_objectives",
    "project_budgets",
    "project_activities",
    "project_status_history",
    "project_documents",
    "document_pages",
    "extracted_facts",
    "rule_sets",
    "rules",
    "assessment_runs",
    "check_results",
    "assessment_missing_items",
    "officer_reviews",
    "planning_runs",
    "recommendations",
    "recommendation_citations",
    "comparisons",
    "comparison_items",
    "convergence_assessments",
    "roadmaps",
    "roadmap_stages",
    "reports",
    "audit_events",
    "processing_jobs",
}


def _tables(conn: psycopg.Connection) -> set[str]:
    rows = conn.execute(
        "select table_name from information_schema.tables "
        "where table_schema = 'public' and table_type = 'BASE TABLE'"
    ).fetchall()
    return {r[0] for r in rows}


@pytest.mark.db
def test_every_expected_table_exists(admin: psycopg.Connection, migrated: str) -> None:
    present = _tables(admin)
    assert present - {"schema_migrations"} == EXPECTED_TABLES


@pytest.mark.db
def test_migrations_recorded_with_checksums(admin: psycopg.Connection, migrated: str) -> None:
    rows = admin.execute(
        "select version, name, checksum, duration_ms from schema_migrations order by version"
    ).fetchall()
    assert [r[0] for r in rows] == [
        "0001",
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
        "0007",
        "0008",
        "0009",
    ]
    for _, _, checksum, duration in rows:
        assert len(checksum) == 64
        assert duration >= 0


@pytest.mark.db
def test_rls_enabled_everywhere_and_forced_except_two_identity_tables(
    admin: psycopg.Connection, migrated: str
) -> None:
    rows = admin.execute(
        """
        select c.relname, c.relrowsecurity, c.relforcerowsecurity
          from pg_class c
          join pg_namespace n on n.oid = c.relnamespace
         where n.nspname = 'public' and c.relkind = 'r'
        """
    ).fetchall()
    state = {name: (enabled, forced) for name, enabled, forced in rows}

    for table in EXPECTED_TABLES:
        enabled, forced = state[table]
        assert enabled, f"{table} has RLS disabled"
        if table in {"roles", "user_roles"}:
            assert not forced, f"{table} must stay NO FORCE for the SECURITY DEFINER helpers"
        else:
            assert forced, f"{table} must FORCE RLS so the table owner is not exempt"

    assert state["schema_migrations"] == (False, False)  # runner table, not application data


@pytest.mark.db
def test_policy_inventory_is_complete(admin: psycopg.Connection, migrated: str) -> None:
    total = admin.execute(
        "select count(*) from pg_policies where schemaname = 'public'"
    ).fetchone()[0]
    assert total >= 65, f"unexpectedly few policies: {total}"

    no_policy = [
        r[0]
        for r in admin.execute(
            """
            select c.relname
              from pg_class c
              join pg_namespace n on n.oid = c.relnamespace
             where n.nspname = 'public' and c.relkind = 'r' and c.relrowsecurity
               and not exists (
                   select 1 from pg_policies p
                    where p.schemaname = 'public' and p.tablename = c.relname
               )
            """
        ).fetchall()
    ]
    assert no_policy == [], f"tables with RLS enabled but no policy: {no_policy}"


@pytest.mark.db
def test_migrations_reverse_and_reapply_cleanly() -> None:
    """Full down/up cycle in an isolated cluster.

    A separate cluster is required: 0007 down drops the ``sw_app`` role, and a
    role cannot be dropped while another database still holds grants to it.
    """

    from urllib.parse import urlparse, urlunparse

    import pgserver
    from conftest import CYCLE_DATA

    data_dir = CYCLE_DATA
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(data_dir)
    base = server.get_uri()
    parts = urlparse(base)
    cycle_url = urlunparse(parts._replace(path="/schemewise_cycle"))

    migrations = runner.discover()
    with psycopg.connect(base, autocommit=True) as conn:
        if not conn.execute(
            "select 1 from pg_database where datname = 'schemewise_cycle'"
        ).fetchone():
            conn.execute("create database schemewise_cycle")

    with psycopg.connect(cycle_url, autocommit=True) as conn:
        runner.up(conn, migrations)
        assert len(_tables(conn)) - 1 == len(EXPECTED_TABLES)

        runner.down(conn, migrations, steps=None, all_=True)
        residual = _tables(conn) - {"schema_migrations"}
        assert residual == set(), f"down left residue: {residual}"
        assert conn.execute("select count(*) from schema_migrations").fetchone()[0] == 0

        runner.up(conn, migrations)
        assert len(_tables(conn)) - 1 == len(EXPECTED_TABLES)
