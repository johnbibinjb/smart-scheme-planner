-- Development seed — SYNTHETIC DATA ONLY.
--
-- Every row here carries a [SYNTHETIC] label and is_synthetic = true where the
-- column exists. RLS hides synthetic catalogue rows unless app.env is
-- development/test (docs/business-rules/data-authority-policy.md).
--
-- This file must never be run against production. `python -m migrations.seed`
-- refuses when APP_ENV=production.

insert into departments (id, code, name, govt_level)
values ('11111111-1111-1111-1111-000000000001', 'DRDA_KK',
        'District Rural Development Agency, Kanniyakumari', 'district')
on conflict (id) do nothing;

insert into districts (id, code, name) values
    ('22222222-2222-2222-2222-000000000001', 'KK', 'Kanniyakumari'),
    ('22222222-2222-2222-2222-000000000002', 'TVL', 'Tirunelveli')
on conflict (id) do nothing;

insert into blocks (id, district_id, code, name) values
    ('33333333-3333-3333-3333-000000000001', '22222222-2222-2222-2222-000000000001', 'KK-1', 'Agastheeswaram'),
    ('33333333-3333-3333-3333-000000000002', '22222222-2222-2222-2222-000000000002', 'TVL-1', 'Palayamkottai')
on conflict (id) do nothing;

insert into panchayats (id, block_id, code, name) values
    ('44444444-4444-4444-4444-000000000001', '33333333-3333-3333-3333-000000000001', 'P-1', '[SYNTHETIC] Sample Panchayat A'),
    ('44444444-4444-4444-4444-000000000002', '33333333-3333-3333-3333-000000000002', 'P-2', '[SYNTHETIC] Sample Panchayat B')
on conflict (id) do nothing;

insert into roles (id, code, name) values
    ('55555555-5555-5555-5555-000000000001', 'admin', 'Administrator'),
    ('55555555-5555-5555-5555-000000000002', 'district_officer', 'District Officer'),
    ('55555555-5555-5555-5555-000000000003', 'block_officer', 'Block Officer'),
    ('55555555-5555-5555-5555-000000000004', 'panchayat_officer', 'Panchayat Officer'),
    ('55555555-5555-5555-5555-000000000005', 'auditor', 'Auditor')
on conflict (id) do nothing;

insert into users (id, email, full_name) values
    ('66666666-6666-6666-6666-000000000001', 'admin@example.test', '[SYNTHETIC] Admin'),
    ('66666666-6666-6666-6666-000000000002', 'district@example.test', '[SYNTHETIC] District Officer'),
    ('66666666-6666-6666-6666-000000000003', 'block@example.test', '[SYNTHETIC] Block Officer'),
    ('66666666-6666-6666-6666-000000000004', 'panchayat@example.test', '[SYNTHETIC] Panchayat Officer'),
    ('66666666-6666-6666-6666-000000000005', 'auditor@example.test', '[SYNTHETIC] Auditor')
on conflict (id) do nothing;

insert into user_roles (user_id, role_id, scope_type, district_id, block_id, panchayat_id) values
    ('66666666-6666-6666-6666-000000000001', '55555555-5555-5555-5555-000000000001', 'global', null, null, null),
    ('66666666-6666-6666-6666-000000000002', '55555555-5555-5555-5555-000000000002', 'district',
     '22222222-2222-2222-2222-000000000001', null, null),
    ('66666666-6666-6666-6666-000000000003', '55555555-5555-5555-5555-000000000003', 'block',
     null, '33333333-3333-3333-3333-000000000002', null),
    ('66666666-6666-6666-6666-000000000004', '55555555-5555-5555-5555-000000000004', 'panchayat',
     null, null, '44444444-4444-4444-4444-000000000001'),
    ('66666666-6666-6666-6666-000000000005', '55555555-5555-5555-5555-000000000005', 'global', null, null, null)
on conflict do nothing;

insert into source_records
    (id, title, publisher, source_type, url, retrieved_at, checksum_sha256, is_synthetic)
values ('77777777-7777-7777-7777-000000000001', '[SYNTHETIC] Development guideline source',
        'Synthetic Publisher', 'guideline', 'https://example.test/guideline.pdf', now(),
        '0000000000000000000000000000000000000000000000000000000000000000', true)
on conflict (id) do nothing;

insert into schemes (id, code, name, scheme_level, sponsoring_department_id)
values ('88888888-8888-8888-8888-000000000001', 'SYN-TEST-01',
        '[SYNTHETIC] Development Test Scheme', 'state', '11111111-1111-1111-1111-000000000001')
on conflict (id) do nothing;

insert into scheme_versions
    (id, scheme_id, version_no, effective_from, verification_status, source_record_id,
     is_synthetic, verified_by, verified_at)
values
    ('99999999-9999-9999-9999-000000000001', '88888888-8888-8888-8888-000000000001', 1,
     '2026-04-01', 'verified', '77777777-7777-7777-7777-000000000001', true,
     '66666666-6666-6666-6666-000000000001', now())
on conflict (id) do nothing;

insert into guideline_documents
    (id, scheme_version_id, source_record_id, title, doc_type, effective_from,
     verification_status, is_synthetic, verified_by, verified_at)
values ('aaaaaaaa-aaaa-aaaa-aaaa-000000000001', '99999999-9999-9999-9999-000000000001',
        '77777777-7777-7777-7777-000000000001', '[SYNTHETIC] Development Guideline v1',
        'scheme_guideline', '2026-04-01', 'verified', true,
        '66666666-6666-6666-6666-000000000001', now())
on conflict (id) do nothing;

insert into guideline_clauses
    (id, guideline_document_id, clause_no, heading, text, page_from, page_to)
values ('bbbbbbbb-bbbb-bbbb-bbbb-000000000001', 'aaaaaaaa-aaaa-aaaa-aaaa-000000000001', '4.2',
        'Synthetic eligibility clause', 'Synthetic clause text used only for development.', 12, 12)
on conflict (id) do nothing;

insert into rule_sets
    (id, scheme_version_id, name, effective_from, verification_status, is_synthetic,
     created_by, reviewed_by, published_at)
values ('cccccccc-cccc-cccc-cccc-000000000001', '99999999-9999-9999-9999-000000000001',
        '[SYNTHETIC] Development rule set', '2026-04-01', 'verified', true,
        '66666666-6666-6666-6666-000000000001', '66666666-6666-6666-6666-000000000002', now())
on conflict (id) do nothing;

insert into rules
    (id, rule_set_id, rule_code, category, title, description, required_inputs,
     expression, expected_evidence, clause_id, verification_status, author_id, reviewer_id, reviewed_at)
values ('dddddddd-dddd-dddd-dddd-000000000001', 'cccccccc-cccc-cccc-cccc-000000000001',
        'SYN-TEST-ELIG-001', 'eligibility', 'Synthetic cost threshold',
        'Synthetic rule: estimated cost must be at least 500000.',
        '[{"key":"project.estimated_cost","type":"number"}]'::jsonb,
        '{"op":"gte","left":{"var":"project.estimated_cost"},"right":{"const":500000}}'::jsonb,
        '{"documents":["dpr"]}'::jsonb, 'bbbbbbbb-bbbb-bbbb-bbbb-000000000001', 'verified',
        '66666666-6666-6666-6666-000000000001', '66666666-6666-6666-6666-000000000002', now())
on conflict (id) do nothing;

insert into projects
    (id, code, title, objective_text, department_id, district_id, block_id, panchayat_id,
     status, estimated_cost, created_by)
values ('eeeeeeee-eeee-eeee-eeee-000000000001', 'KK/SYN/2026/001',
        '[SYNTHETIC] Solarise panchayat buildings', 'Synthetic objective for development.',
        '11111111-1111-1111-1111-000000000001', '22222222-2222-2222-2222-000000000001',
        '33333333-3333-3333-3333-000000000001', '44444444-4444-4444-4444-000000000001',
        'compliance_review', 750000, '66666666-6666-6666-6666-000000000002')
on conflict (id) do nothing;
