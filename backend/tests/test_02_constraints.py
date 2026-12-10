"""Constraints and triggers: the schema refuses the records the policy forbids."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from psycopg import errors

from conftest import (
    ASSESSMENT_RUN,
    CLAUSE,
    GUIDELINE,
    PROJECT_DOC,
    PROJECT_KK,
    RULE,
    RULE_SET,
    SCHEME,
    SOURCE,
    SV_DRAFT,
    SV_SYNTHETIC,
    SV_VERIFIED,
    USER_ADMIN,
    USER_DISTRICT,
)


def expect(conn: psycopg.Connection, exc_type: type[Exception], sql: str, params=None) -> None:
    """Run SQL that must fail, inside a savepoint so the outer transaction survives."""

    with pytest.raises(exc_type):
        with conn.transaction():
            conn.execute(sql, params)


@pytest.mark.db
def test_duplicate_scheme_code_rejected(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.UniqueViolation,
        "insert into schemes (code, name, scheme_level) values ('SYN-TEST-01', 'dup', 'state')",
    )


@pytest.mark.db
def test_verified_scheme_version_requires_source(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into scheme_versions
            (scheme_id, version_no, effective_from, verification_status, verified_by, verified_at)
        values (%s, 90, '2026-01-01', 'verified', %s, now())
        """,
        (SCHEME, USER_ADMIN),
    )


@pytest.mark.db
def test_verified_scheme_version_requires_verifier(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into scheme_versions
            (scheme_id, version_no, effective_from, verification_status, source_record_id)
        values (%s, 91, '2026-01-01', 'verified', %s)
        """,
        (SCHEME, SOURCE),
    )


@pytest.mark.db
def test_supersede_must_point_backwards_within_same_scheme(admin: psycopg.Connection) -> None:
    admin.execute(
        "insert into schemes (code, name, scheme_level) values ('SYN-TEST-02', 'Other scheme', 'state')"
    )
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into scheme_versions (scheme_id, version_no, effective_from, supersedes_version_id)
        select id, 1, '2026-01-01', %s from schemes where code = 'SYN-TEST-02'
        """,
        (SV_VERIFIED,),
    )


@pytest.mark.db
def test_verified_guideline_requires_effective_date(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into guideline_documents
            (scheme_version_id, source_record_id, title, doc_type, verification_status,
             verified_by, verified_at)
        values (%s, %s, 'No date guideline', 'go', 'verified', %s, now())
        """,
        (SV_VERIFIED, SOURCE, USER_ADMIN),
    )


@pytest.mark.db
def test_funding_shares_cannot_exceed_one_hundred(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into funding_conditions
            (scheme_version_id, component, funding_pattern, central_share_pct, state_share_pct)
        values (%s, 'civil_works', 'ratio', 60, 60)
        """,
        (SV_VERIFIED,),
    )


@pytest.mark.db
def test_convergence_pair_must_be_ordered(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into convergence_rules
            (scheme_version_a_id, scheme_version_b_id, outcome, clause_id)
        values (%s, %s, 'permitted', %s)
        """,
        (SV_DRAFT, SV_VERIFIED, CLAUSE),
    )


@pytest.mark.db
def test_convergence_pair_is_unique(admin: psycopg.Connection) -> None:
    params = (SV_VERIFIED, SV_SYNTHETIC, CLAUSE)
    sql = """
        insert into convergence_rules
            (scheme_version_a_id, scheme_version_b_id, outcome, clause_id)
        values (%s, %s, 'permitted', %s)
    """
    admin.execute(sql, params)
    expect(admin, errors.UniqueViolation, sql, params)


@pytest.mark.db
def test_overlapping_verified_rule_sets_rejected(admin: psycopg.Connection) -> None:
    # RULE_SET already governs SV_VERIFIED from 2026-04-01 with no end date.
    expect(
        admin,
        errors.ExclusionViolation,
        """
        insert into rule_sets
            (scheme_version_id, name, effective_from, effective_to, verification_status,
             created_by, reviewed_by, published_at)
        values (%s, 'Overlapping set', '2026-06-01', '2026-12-31', 'verified', %s, %s, now())
        """,
        (SV_VERIFIED, USER_ADMIN, USER_DISTRICT),
    )


@pytest.mark.db
def test_verified_rule_requires_clause_citation(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into rules
            (rule_set_id, rule_code, category, title, description, expression,
             verification_status, author_id, reviewer_id, reviewed_at)
        values (%s, 'SYN-UNSOURCED-001', 'eligibility', 'No citation', 'Must be rejected',
                '{}'::jsonb, 'verified', %s, %s, now())
        """,
        (RULE_SET, USER_ADMIN, USER_DISTRICT),
    )


@pytest.mark.db
def test_extracted_fact_holds_exactly_one_value(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into extracted_facts
            (project_id, field_key, value_text, value_num, confidence)
        values (%s, 'project.estimated_cost', 'five lakh', 500000, 0.9)
        """,
        (PROJECT_KK,),
    )


@pytest.mark.db
def test_project_document_checksum_must_be_sha256(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into project_documents
            (project_id, document_type, original_filename, mime_type, size_bytes,
             checksum_sha256, storage_path, uploaded_by)
        values (%s, 'dpr', 'x.pdf', 'application/pdf', 10, 'not-a-checksum', 'x/y.pdf', %s)
        """,
        (PROJECT_KK, USER_DISTRICT),
    )


@pytest.mark.db
def test_duplicate_upload_in_same_project_rejected(admin: psycopg.Connection) -> None:
    checksum = admin.execute(
        "select checksum_sha256 from project_documents where id = %s", (PROJECT_DOC,)
    ).fetchone()[0]
    expect(
        admin,
        errors.UniqueViolation,
        """
        insert into project_documents
            (project_id, document_type, original_filename, mime_type, size_bytes,
             checksum_sha256, storage_path, uploaded_by)
        values (%s, 'dpr', 'copy.pdf', 'application/pdf', 10, %s, 'x/copy.pdf', %s)
        """,
        (PROJECT_KK, checksum, USER_DISTRICT),
    )


@pytest.mark.db
def test_audit_events_are_append_only(admin: psycopg.Connection) -> None:
    admin.execute("insert into audit_events (action) values ('schema.test')")
    expect(admin, errors.CheckViolation, "update audit_events set action = 'tampered'")
    expect(admin, errors.CheckViolation, "delete from audit_events")


@pytest.mark.db
def test_issued_report_is_immutable(admin: psycopg.Connection) -> None:
    admin.execute(
        """
        insert into reports
            (project_id, report_type, assessment_run_id, status, content_snapshot, generated_by)
        values (%s, 'compliance', %s, 'issued', '{}'::jsonb, %s)
        """,
        (PROJECT_KK, ASSESSMENT_RUN, USER_DISTRICT),
    )
    expect(admin, errors.CheckViolation, "update reports set content_snapshot = '{\"x\": 1}'::jsonb")


@pytest.mark.db
def test_eligibility_criterion_rule_reference_is_enforced(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.ForeignKeyViolation,
        """
        insert into eligibility_criteria
            (scheme_version_id, criterion_code, title, description, applies_to, rule_id)
        values (%s, 'SYN-ORPHAN', 'Orphan', 'Points at a missing rule', 'applicant', %s)
        """,
        (SV_VERIFIED, str(uuid.uuid4())),
    )


@pytest.mark.db
def test_check_result_status_is_an_enum(admin: psycopg.Connection) -> None:
    expect(
        admin,
        errors.InvalidTextRepresentation,
        """
        insert into check_results (assessment_run_id, rule_id, status, reason)
        values (%s, %s, 'MAYBE', 'not a valid status')
        """,
        (ASSESSMENT_RUN, RULE),
    )


@pytest.mark.db
def test_check_result_is_unique_per_rule_and_run(admin: psycopg.Connection) -> None:
    sql = """
        insert into check_results (assessment_run_id, rule_id, status, reason, clause_id)
        values (%s, %s, 'PENDING', 'evidence not supplied', %s)
    """
    params = (ASSESSMENT_RUN, RULE, CLAUSE)
    admin.execute(sql, params)
    expect(admin, errors.UniqueViolation, sql, params)


@pytest.mark.db
def test_verified_rule_set_needs_two_people(admin: psycopg.Connection) -> None:
    # SV_SYNTHETIC has no verified rule set, so only the four-eyes CHECK applies.
    expect(
        admin,
        errors.CheckViolation,
        """
        insert into rule_sets
            (scheme_version_id, name, effective_from, verification_status, created_by, reviewed_by, published_at)
        values (%s, 'Self-approved', '2027-01-01', 'verified', %s, %s, now())
        """,
        (SV_SYNTHETIC, USER_ADMIN, USER_ADMIN),
    )
