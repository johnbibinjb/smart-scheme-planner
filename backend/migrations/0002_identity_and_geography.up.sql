-- 0002 — Identity, organisation and geography
-- Reversible: 0002_identity_and_geography.down.sql
--
-- Identity provider is Supabase Auth (ADR-0001): this schema stores no
-- credential material. public.users.id is auth.users.id / the JWT sub.

CREATE TABLE departments (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code           text NOT NULL UNIQUE,
    name           text NOT NULL CHECK (length(btrim(name)) > 0),
    govt_level     govt_level NOT NULL,
    parent_id      uuid REFERENCES departments(id),
    is_active      boolean NOT NULL DEFAULT true,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT departments_no_self_parent CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE TRIGGER departments_touch_updated_at
    BEFORE UPDATE ON departments
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE districts (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code        text NOT NULL UNIQUE,
    name        text NOT NULL,
    state_code  text NOT NULL DEFAULT 'TN',
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER districts_touch_updated_at
    BEFORE UPDATE ON districts
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE blocks (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    district_id  uuid NOT NULL REFERENCES districts(id),
    code         text NOT NULL UNIQUE,
    name         text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX blocks_district_id_idx ON blocks (district_id);

CREATE TRIGGER blocks_touch_updated_at
    BEFORE UPDATE ON blocks
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE panchayats (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    block_id    uuid NOT NULL REFERENCES blocks(id),
    code        text NOT NULL UNIQUE,
    name        text NOT NULL,
    village_type text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX panchayats_block_id_idx ON panchayats (block_id);

CREATE TRIGGER panchayats_touch_updated_at
    BEFORE UPDATE ON panchayats
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE users (
    id                 uuid PRIMARY KEY,
    email              text NOT NULL,
    full_name          text NOT NULL CHECK (length(btrim(full_name)) > 0),
    auth_provider      text NOT NULL DEFAULT 'supabase'
                       CHECK (auth_provider IN ('supabase', 'local')),
    is_active          boolean NOT NULL DEFAULT true,
    last_sign_in_at    timestamptz,
    profile_synced_at  timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT users_email_lowercase CHECK (email = lower(btrim(email))),
    CONSTRAINT users_email_shape CHECK (position('@' IN email) > 1)
);

CREATE UNIQUE INDEX users_email_key ON users (lower(email));

COMMENT ON COLUMN users.id IS
    'Mirrors auth.users.id. No password material is stored here (ADR-0001).';

CREATE TRIGGER users_touch_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

CREATE TABLE roles (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code         role_code NOT NULL UNIQUE,
    name         text NOT NULL,
    description  text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER roles_touch_updated_at
    BEFORE UPDATE ON roles
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();

-- Scope is modelled as three nullable FKs rather than a polymorphic scope_id,
-- so the database can enforce referential integrity. Exactly one column is
-- populated, matching scope_type.
CREATE TABLE user_roles (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id       uuid NOT NULL REFERENCES roles(id),
    scope_type    scope_type NOT NULL DEFAULT 'global',
    district_id   uuid REFERENCES districts(id),
    block_id      uuid REFERENCES blocks(id),
    panchayat_id  uuid REFERENCES panchayats(id),
    granted_by    uuid REFERENCES users(id),
    granted_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT user_roles_scope_matches_type CHECK (
        (scope_type = 'global'    AND district_id IS NULL AND block_id IS NULL AND panchayat_id IS NULL)
     OR (scope_type = 'district'  AND district_id IS NOT NULL AND block_id IS NULL AND panchayat_id IS NULL)
     OR (scope_type = 'block'     AND district_id IS NULL AND block_id IS NOT NULL AND panchayat_id IS NULL)
     OR (scope_type = 'panchayat' AND district_id IS NULL AND block_id IS NULL AND panchayat_id IS NOT NULL)
    )
);

CREATE UNIQUE INDEX user_roles_unique_grant ON user_roles (
    user_id,
    role_id,
    scope_type,
    coalesce(district_id, '00000000-0000-0000-0000-000000000000'::uuid),
    coalesce(block_id, '00000000-0000-0000-0000-000000000000'::uuid),
    coalesce(panchayat_id, '00000000-0000-0000-0000-000000000000'::uuid)
);

CREATE INDEX user_roles_user_id_idx ON user_roles (user_id);

CREATE TABLE officer_profiles (
    user_id        uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    designation    text NOT NULL,
    employee_code  text UNIQUE,
    department_id  uuid REFERENCES departments(id),
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER officer_profiles_touch_updated_at
    BEFORE UPDATE ON officer_profiles
    FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at();
