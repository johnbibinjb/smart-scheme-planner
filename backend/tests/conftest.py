"""Shared fixtures: a real PostgreSQL instance, migrations, and a login role.

Nothing here mocks the database. RLS is only proven if the queries run as a
non-superuser role, so the suite creates ``sw_test_app`` (member of ``sw_app``,
no BYPASSRLS) and connects as it.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from migrations import runner  # noqa: E402

# PostgreSQL refuses to start reliably on a synced folder (OneDrive locking).
# Test clusters live outside the repository, in the OS temp directory.
DATA_ROOT = Path(
    os.environ.get("SCHEMEWISE_PGDATA_ROOT", str(Path(tempfile.gettempdir()) / "schemewise-pg"))
)
PGDATA = DATA_ROOT / "main"
CYCLE_DATA = DATA_ROOT / "cycle"
TEST_DB = "schemewise_test"
APP_ROLE = "sw_test_app"
APP_PASSWORD = "test_password"

# Deterministic identifiers keep assertions readable.
DEPT_DRDA = "11111111-1111-1111-1111-000000000001"
DISTRICT_KK = "22222222-2222-2222-2222-000000000001"
DISTRICT_TVL = "22222222-2222-2222-2222-000000000002"
BLOCK_KK1 = "33333333-3333-3333-3333-000000000001"
BLOCK_TVL1 = "33333333-3333-3333-3333-000000000002"
PANCHAYAT_KK1 = "44444444-4444-4444-4444-000000000001"
PANCHAYAT_TVL1 = "44444444-4444-4444-4444-000000000002"

ROLE_ADMIN = "55555555-5555-5555-5555-000000000001"
ROLE_DISTRICT = "55555555-5555-5555-5555-000000000002"
ROLE_BLOCK = "55555555-5555-5555-5555-000000000003"
ROLE_PANCHAYAT = "55555555-5555-5555-5555-000000000004"
ROLE_AUDITOR = "55555555-5555-5555-5555-000000000005"

USER_ADMIN = "66666666-6666-6666-6666-000000000001"
USER_DISTRICT = "66666666-6666-6666-6666-000000000002"
USER_BLOCK_TVL = "66666666-6666-6666-6666-000000000003"
USER_PANCHAYAT_KK = "66666666-6666-6666-6666-000000000004"
USER_AUDITOR = "66666666-6666-6666-6666-000000000005"

SOURCE = "77777777-7777-7777-7777-000000000001"
SCHEME = "88888888-8888-8888-8888-000000000001"
SV_VERIFIED = "99999999-9999-9999-9999-000000000001"
SV_DRAFT = "99999999-9999-9999-9999-000000000002"
SV_SYNTHETIC = "99999999-9999-9999-9999-000000000003"
GUIDELINE = "aaaaaaaa-aaaa-aaaa-aaaa-000000000001"
CLAUSE = "bbbbbbbb-bbbb-bbbb-bbbb-000000000001"
RULE_SET = "cccccccc-cccc-cccc-cccc-000000000001"
RULE = "dddddddd-dddd-dddd-dddd-000000000001"
PROJECT_KK = "eeeeeeee-eeee-eeee-eeee-000000000001"
PROJECT_TVL = "eeeeeeee-eeee-eeee-eeee-000000000002"
PROJECT_KK_DRAFT = "eeeeeeee-eeee-eeee-eeee-000000000003"
PROJECT_DOC = "ffffffff-ffff-ffff-ffff-000000000001"
PROJECT_DOC_DRAFT = "ffffffff-ffff-ffff-ffff-000000000002"
ASSESSMENT_RUN = "12121212-1212-1212-1212-000000000001"


def _with_database(url: str, name: str) -> str:
    parts = urlparse(url)
    return urlunparse(parts._replace(path="/" + name))


def _with_credentials(url: str, user: str, password: str) -> str:
    parts = urlparse(url)
    host = parts.hostname or "127.0.0.1"
    port = parts.port or 5432
    netloc = f"{user}:{password}@{host}:{port}"
    return urlunparse(parts._replace(netloc=netloc))


def _start_pgserver(data_dir: Path) -> str:
    import pgserver

    data_dir.parent.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(data_dir)
    return server.get_uri()


@pytest.fixture(scope="session")
def admin_url() -> str:
    """Connection URL for the test database, owned by a privileged user."""

    base = os.environ.get("TEST_DATABASE_URL") or _start_pgserver(PGDATA)
    target = base if os.environ.get("TEST_DATABASE_URL") else _with_database(base, TEST_DB)

    with psycopg.connect(base, autocommit=True) as conn:
        exists = conn.execute("select 1 from pg_database where datname = %s", (TEST_DB,)).fetchone()
        if not exists and not os.environ.get("TEST_DATABASE_URL"):
            conn.execute(f'create database "{TEST_DB}"')
    return target


@pytest.fixture(scope="session")
def migrated(admin_url: str) -> str:
    """Apply every migration once, then create the non-superuser login role."""

    migrations = runner.discover()
    with psycopg.connect(admin_url, autocommit=True) as conn:
        runner.up(conn, migrations)

    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(
            f"""
            do $$
            begin
                if not exists (select 1 from pg_roles where rolname = '{APP_ROLE}') then
                    create role {APP_ROLE} login password '{APP_PASSWORD}' in role sw_app;
                end if;
            end;
            $$;
            """
        )
        conn.execute(f"alter role {APP_ROLE} set row_security = on")
        _load_fixtures(conn)
    return admin_url


def _load_fixtures(conn: psycopg.Connection) -> None:
    """Synthetic, clearly labelled fixtures. Same inserts the seed script uses."""

    conn.execute(
        """
        insert into departments (id, code, name, govt_level)
        values (%s, 'DRDA_KK', 'District Rural Development Agency, Kanniyakumari', 'district')
        on conflict (id) do nothing
        """,
        (DEPT_DRDA,),
    )
    conn.execute(
        """
        insert into districts (id, code, name) values
            (%s, 'KK', 'Kanniyakumari'), (%s, 'TVL', 'Tirunelveli')
        on conflict (id) do nothing
        """,
        (DISTRICT_KK, DISTRICT_TVL),
    )
    conn.execute(
        """
        insert into blocks (id, district_id, code, name) values
            (%s, %s, 'KK-1', 'Agastheeswaram'), (%s, %s, 'TVL-1', 'Palayamkottai')
        on conflict (id) do nothing
        """,
        (BLOCK_KK1, DISTRICT_KK, BLOCK_TVL1, DISTRICT_TVL),
    )
    conn.execute(
        """
        insert into panchayats (id, block_id, code, name) values
            (%s, %s, 'P-1', 'Synthetic Panchayat A'), (%s, %s, 'P-2', 'Synthetic Panchayat B')
        on conflict (id) do nothing
        """,
        (PANCHAYAT_KK1, BLOCK_KK1, PANCHAYAT_TVL1, BLOCK_TVL1),
    )
    conn.execute(
        """
        insert into roles (id, code, name) values
            (%s, 'admin', 'Administrator'),
            (%s, 'district_officer', 'District Officer'),
            (%s, 'block_officer', 'Block Officer'),
            (%s, 'panchayat_officer', 'Panchayat Officer'),
            (%s, 'auditor', 'Auditor')
        on conflict (id) do nothing
        """,
        (ROLE_ADMIN, ROLE_DISTRICT, ROLE_BLOCK, ROLE_PANCHAYAT, ROLE_AUDITOR),
    )
    conn.execute(
        """
        insert into users (id, email, full_name) values
            (%s, 'admin@example.test', 'Synthetic Admin'),
            (%s, 'district@example.test', 'Synthetic District Officer'),
            (%s, 'block@example.test', 'Synthetic Block Officer'),
            (%s, 'panchayat@example.test', 'Synthetic Panchayat Officer'),
            (%s, 'auditor@example.test', 'Synthetic Auditor')
        on conflict (id) do nothing
        """,
        (USER_ADMIN, USER_DISTRICT, USER_BLOCK_TVL, USER_PANCHAYAT_KK, USER_AUDITOR),
    )
    conn.execute(
        """
        insert into user_roles (user_id, role_id, scope_type, district_id, block_id, panchayat_id)
        values
            (%s, %s, 'global', null, null, null),
            (%s, %s, 'district', %s, null, null),
            (%s, %s, 'block', null, %s, null),
            (%s, %s, 'panchayat', null, null, %s),
            (%s, %s, 'global', null, null, null)
        on conflict do nothing
        """,
        (
            USER_ADMIN, ROLE_ADMIN,
            USER_DISTRICT, ROLE_DISTRICT, DISTRICT_KK,
            USER_BLOCK_TVL, ROLE_BLOCK, BLOCK_TVL1,
            USER_PANCHAYAT_KK, ROLE_PANCHAYAT, PANCHAYAT_KK1,
            USER_AUDITOR, ROLE_AUDITOR,
        ),
    )
    conn.execute(
        """
        insert into source_records (id, title, publisher, source_type, url, retrieved_at, checksum_sha256)
        values (%s, '[SYNTHETIC] Test guideline source', 'Synthetic Publisher', 'guideline',
                'https://example.test/guideline.pdf', now(), '0000000000000000000000000000000000000000000000000000000000000000')
        on conflict (id) do nothing
        """,
        (SOURCE,),
    )
    conn.execute(
        """
        insert into schemes (id, code, name, scheme_level, sponsoring_department_id)
        values (%s, 'SYN-TEST-01', '[SYNTHETIC] Test Scheme', 'state', %s)
        on conflict (id) do nothing
        """,
        (SCHEME, DEPT_DRDA),
    )
    conn.execute(
        """
        insert into scheme_versions
            (id, scheme_id, version_no, effective_from, verification_status, source_record_id,
             is_synthetic, verified_by, verified_at)
        values
            (%s, %s, 1, '2026-04-01', 'verified', %s, true, %s, now()),
            (%s, %s, 2, '2026-10-01', 'draft', %s, true, null, null),
            (%s, %s, 3, '2026-11-01', 'verified', %s, true, %s, now())
        on conflict (id) do nothing
        """,
        (
            SV_VERIFIED, SCHEME, SOURCE, USER_ADMIN,
            SV_DRAFT, SCHEME, SOURCE,
            SV_SYNTHETIC, SCHEME, SOURCE, USER_ADMIN,
        ),
    )
    conn.execute(
        """
        insert into guideline_documents
            (id, scheme_version_id, source_record_id, title, doc_type, effective_from,
             verification_status, is_synthetic, verified_by, verified_at)
        values (%s, %s, %s, '[SYNTHETIC] Test Guideline v1', 'scheme_guideline', '2026-04-01',
                'verified', true, %s, now())
        on conflict (id) do nothing
        """,
        (GUIDELINE, SV_VERIFIED, SOURCE, USER_ADMIN),
    )
    conn.execute(
        """
        insert into guideline_clauses (id, guideline_document_id, clause_no, heading, text, page_from, page_to)
        values (%s, %s, '4.2', 'Synthetic eligibility clause',
                'Synthetic clause text used only for tests.', 12, 12)
        on conflict (id) do nothing
        """,
        (CLAUSE, GUIDELINE),
    )
    conn.execute(
        """
        insert into rule_sets
            (id, scheme_version_id, name, effective_from, verification_status, is_synthetic,
             created_by, reviewed_by, published_at)
        values (%s, %s, '[SYNTHETIC] Test rule set', '2026-04-01', 'verified', true,
                %s, %s, now())
        on conflict (id) do nothing
        """,
        (RULE_SET, SV_VERIFIED, USER_ADMIN, USER_DISTRICT),
    )
    conn.execute(
        """
        insert into rules
            (id, rule_set_id, rule_code, category, title, description, required_inputs,
             expression, expected_evidence, clause_id, verification_status, author_id,
             reviewer_id, reviewed_at)
        values (%s, %s, 'SYN-TEST-ELIG-001', 'eligibility', 'Synthetic cost threshold',
                'Synthetic rule: estimated cost must be at least 500000.',
                '[{"key":"project.estimated_cost","type":"number"}]'::jsonb,
                '{"op":"gte","left":{"var":"project.estimated_cost"},"right":{"const":500000}}'::jsonb,
                '{"documents":["dpr"]}'::jsonb, %s, 'verified', %s, %s, now())
        on conflict (id) do nothing
        """,
        (RULE, RULE_SET, CLAUSE, USER_ADMIN, USER_DISTRICT),
    )
    conn.execute(
        """
        insert into projects
            (id, code, title, objective_text, department_id, district_id, block_id,
             panchayat_id, status, estimated_cost, created_by)
        values
            (%s, 'KK/SYN/2026/001', '[SYNTHETIC] Solarise panchayat buildings',
             'Synthetic objective', %s, %s, %s, %s, 'compliance_review', 750000, %s),
            (%s, 'TVL/SYN/2026/002', '[SYNTHETIC] Other district project',
             'Synthetic objective', %s, %s, %s, %s, 'draft', 250000, %s),
            (%s, 'KK/SYN/2026/003', '[SYNTHETIC] Draft project in Kanniyakumari',
             'Synthetic objective', %s, %s, %s, %s, 'draft', 100000, %s)
        on conflict (id) do nothing
        """,
        (
            PROJECT_KK, DEPT_DRDA, DISTRICT_KK, BLOCK_KK1, PANCHAYAT_KK1, USER_DISTRICT,
            PROJECT_TVL, DEPT_DRDA, DISTRICT_TVL, BLOCK_TVL1, PANCHAYAT_TVL1, USER_BLOCK_TVL,
            PROJECT_KK_DRAFT, DEPT_DRDA, DISTRICT_KK, BLOCK_KK1, PANCHAYAT_KK1, USER_DISTRICT,
        ),
    )
    conn.execute(
        """
        insert into project_documents
            (id, project_id, document_type, original_filename, mime_type, detected_mime_type,
             size_bytes, checksum_sha256, storage_path, upload_status, uploaded_by)
        values
            (%s, %s, 'dpr', 'dpr.pdf', 'application/pdf', 'application/pdf', 1024,
             repeat('a', 64), 'tests/dpr.pdf', 'extracted', %s),
            (%s, %s, 'dpr', 'draft.pdf', 'application/pdf', 'application/pdf', 2048,
             repeat('b', 64), 'tests/draft.pdf', 'extracted', %s)
        on conflict (id) do nothing
        """,
        (PROJECT_DOC, PROJECT_KK, USER_DISTRICT, PROJECT_DOC_DRAFT, PROJECT_KK_DRAFT, USER_DISTRICT),
    )
    conn.execute(
        """
        insert into assessment_runs
            (id, project_id, scheme_version_id, rule_set_id, guideline_document_id,
             status, evidence_sufficiency, initiated_by, completed_at)
        values (%s, %s, %s, %s, %s, 'completed', 'partial', %s, now())
        on conflict (id) do nothing
        """,
        (ASSESSMENT_RUN, PROJECT_KK, SV_VERIFIED, RULE_SET, GUIDELINE, USER_DISTRICT),
    )


@pytest.fixture(scope="session")
def app_url(admin_url: str, migrated: str) -> str:
    return _with_credentials(admin_url, APP_ROLE, APP_PASSWORD)


@pytest.fixture()
def admin(admin_url: str, migrated: str):
    conn = psycopg.connect(
        admin_url,
        autocommit=False,
        options="-c lock_timeout=5000 -c statement_timeout=60000",
    )
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture()
def app(app_url: str, migrated: str):
    """A non-superuser session. Identity is injected per test."""

    conn = psycopg.connect(
        app_url,
        autocommit=False,
        options="-c lock_timeout=5000 -c statement_timeout=60000",
    )
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


def act_as(conn: psycopg.Connection, user_id: str, env: str = "test", write_context: str = "request") -> None:
    conn.execute(
        "select set_config('app.user_id', %s, true), "
        "       set_config('app.env', %s, true), "
        "       set_config('app.write_context', %s, true)",
        (user_id, env, write_context),
    )
