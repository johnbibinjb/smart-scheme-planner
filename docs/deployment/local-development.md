# Local Development — Database

Applies to: Phase 1 (database foundation). No application server exists yet.

## 1. Prerequisites

| Requirement | Version | Why |
|---|---|---|
| Python | **3.12.x** | Pinned. The test-only PostgreSQL package (`pgserver`) ships wheels up to cp312; production runtime targets the same version to avoid a second interpreter. |
| PostgreSQL | 16.x | Local dev/test only. Production is Supabase PostgreSQL. |
| Node | 20+ | Not used in Phase 1. |

The machine default is Python 3.14. Do **not** create the backend virtualenv with
it: `torch` / `sentence-transformers` / `chromadb` (Phase 4) and `pgserver`
(Phase 1 tests) do not all provide 3.14 wheels. Use `uv venv --python 3.12`.

## 2. First-time setup

```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
```

Copy `backend/.env.example` to `backend/.env` and fill in real values. Never
commit `.env`.

## 3. Start a local database

```powershell
cd backend
$url = .\.venv\Scripts\python.exe ..\scripts\dev_db.py --create-db | Select-String '^postgresql://'
$env:DATABASE_URL = $url.Line
```

The script prints a `postgresql://` URL and leaves the server running
(`cleanup_mode=None`). Data lives under
`%LOCALAPPDATA%\SchemeWise\pgdata`, deliberately **outside** the project folder:
PostgreSQL and OneDrive fight over file locks, which produces
`could not open file "./log": sharing violation` and a server that will not
start.

Stop it with:

```powershell
.\.venv\Scripts\python.exe ..\scripts\dev_db.py --stop
```

`--stop` runs `pg_ctl -w stop` and **keeps the data directory**. Starting again
later returns the same cluster on a new port; migrations and seeded rows are
still there (verified). If another process still holds a database connection the
script exits non-zero instead of pretending the server stopped.

## 4. Apply migrations and seed

```powershell
$env:DATABASE_URL = "<url from step 3>"
$env:APP_ENV = "development"

.\.venv\Scripts\python.exe -m migrations.runner status
.\.venv\Scripts\python.exe -m migrations.runner up
.\.venv\Scripts\python.exe -m migrations.runner down --steps 1     # roll back one
.\.venv\Scripts\python.exe -m migrations.runner down --all         # full rollback

.\.venv\Scripts\python.exe -m migrations.seed --env development
.\.venv\Scripts\python.exe -m app.database.healthcheck
```

`migrations.seed` **refuses to run** when `APP_ENV=production`. Seeded rows are
labelled `[SYNTHETIC]` and carry `is_synthetic = true`.

`healthcheck` prints JSON and exits non-zero on failure:

```json
{
  "ok": true,
  "database": "schemewise_dev",
  "db_user": "postgres",
  "server_version": "16.2",
  "public_tables": 51,
  "migrations_applied": 7,
  "rls_helpers_present": true
}
```

## 5. Run the database test suite

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

The suite starts its own PostgreSQL cluster (separate data directory, separate
port) and needs no manually provisioned database. It creates a **non-superuser
login role** (`sw_test_app`, member of `sw_app`, no `BYPASSRLS`) and runs every
RLS assertion as that role — a superuser session would silently bypass every
policy and the tests would prove nothing.

Expected: **40 passed** on a cold cluster in under a minute.

To use an existing database instead, set `TEST_DATABASE_URL`. It is assumed
disposable; migrations are applied to it.

## 6. Why these dependencies (Phase 1)

| Package | Reason |
|---|---|
| `psycopg[binary]` | Driver used by the migration runner, healthcheck and tests |
| `sqlalchemy` | Session/engine layer (`app/database/engine.py`); repositories arrive in Phase 2 |
| `pydantic-settings` | Typed configuration with `.env` loading and fail-closed defaults |
| `pytest` | Test runner |
| `pgserver` | **Development/test only.** Bundles PostgreSQL 16 so the schema and RLS policies can be proven without a cloud project or Docker |

No web framework is installed in Phase 1. FastAPI arrives with Phase 2.

## 7. Known environment gaps

| Gap | Effect | Action |
|---|---|---|
| Tesseract not installed | Engine B OCR branch cannot be tested locally | Install it before Phase 4; Render needs the binary in the image |
| No Docker on this machine | `docker compose` workflow unavailable | The `pgserver` path above substitutes |
| Project folder is inside OneDrive | `node_modules` / `.venv` sync churn; PostgreSQL refuses to run there | Keep database data outside the folder; consider excluding the project from sync |
| Production is Supabase | Local PostgreSQL has no `auth` schema, no `auth.uid()` | `app.current_user_id()` guards for that with `to_regprocedure`; verified by the test suite |

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `could not open file "./log": sharing violation` | Cluster in a synced folder | Delete the cluster, use the default `%LOCALAPPDATA%` path |
| `role "sw_app" does not exist` | Migrations not applied | `python -m migrations.runner up` |
| `migrations_applied: 0` | Wrong database in `DATABASE_URL` | Check the URL path; each database has its own `schema_migrations` |
| `permission denied for table ...` | Connected as a non-member role | The runtime login must be a member of `sw_app` |
| Tests hang | A session holds a lock while DDL runs elsewhere | Test connections set `lock_timeout=5000`; a hang now becomes a clear error |
