# Learned lessons

Everything this project learned, in one file, so a new session reads one place:

- **LL-nnn: decisions and working rules**, how we work and what we decided.
- **L-nnn: errors and their fixes**, every error met during development with its fix, so the same
  error is never debugged twice. Rules: `.claude/rules/lessons-learned.md`.

IDs are never renumbered; new ones continue each sequence (next: LL-004, L-024).

**Before debugging:** search this file for the error text or a keyword, for example
`grep -n -i "asyncpg" LEARNED_LESSONS.md`, or search for a tag like `#alembic`.
**After fixing a new error:** add an `L-nnn` entry at the top of "Errors and fixes" before the milestone is
marked done. If a known fix did not work, update that entry instead of adding a duplicate.

## Status (LL entries)

- **VERIFIED**: the proof listed in the entry was checked (a command, a test or a commit) and still holds.
- **OPEN**: stated but not proven, or the meaning is not confirmed. Never treat an OPEN entry as settled.

`L` entries are fixed errors: each names the fix and the test or check that prevents it, and has no status line.

## Tags (L entries)

`#setup` `#docker` `#uv` `#npm` `#vite` `#pwa` `#ios` `#android` `#fastapi` `#sqlalchemy` `#alembic`
`#postgres` `#minio` `#s3` `#procrastinate` `#auth` `#api` `#money` `#pdf` `#offline` `#push` `#ci`
`#pytest` `#playwright` `#vitest` `#deploy` `#website` `#seaweedfs` `#typescript`
Add a new tag here when no existing one fits.

## Entry formats

Decisions and working rules (`LL`), newest first:

```
### LL-<nnn> · <short title>
- Status: VERIFIED | OPEN · Date: YYYY-MM-DD · Source: <decision id, commit, conversation>
- Lesson: <one or two sentences>
- Proof: <exact command, test name or commit that shows it; for OPEN: what is missing>
- Applies to: <files, rules, milestones>
```

Errors and fixes (`L`), newest first. Keep the error text exact so a search finds it:

```
### L-<nnn> · <short title>
- Date: YYYY-MM-DD · Milestone: <e.g. A4> · Tags: #tag #tag
- Error / symptom: `<exact error message or what you saw>`
- Where: <command, file, screen, device>
- Root cause: <why it happened>
- Fix: <exact steps, commands or code change; commit link>
- Prevention: <test case ID added, rule, config, or check>
- Seen again: <dates this fix was reused, if any>
```

## Decisions and working rules (LL)

### LL-003 · Merging needs the owner's explicit request
- Status: OPEN · Date: 2026-12-09 · Source: `.claude/rules/git-workflow.md`, owner instruction in the A1 session
- Lesson: An agent merges a pull request only when the owner asks for that merge in the same conversation.
  Opening a pull request and merging one are separate requests; asking for one is not asking for the other.
- Proof: the rule is written in `.claude/rules/git-workflow.md` and `CLAUDE.md`. The guard hook does **not** enforce
  it: `node .claude/hooks/guard-git.test.cjs` lists `gh pr merge 6 --squash` as allowed, so only the written rule
  stands in the way. Missing: a record of the incident that prompted this entry (none is in the repository), and
  the owner's decision whether a hook should ask before `gh pr merge`.
- Applies to: every agent session; `.claude/hooks/guard-git.cjs`.

### LL-002 · A guard-hook change counts only once it is on `main` and pulled
- Status: OPEN · Date: 2026-12-09 · Source: owner instruction after the guard blocked `gh pr create`
- Lesson: The guard hook (`.claude/hooks/guard-git.cjs`) is read from the checked-out working tree. Changing it on a
  feature branch does nothing for a terminal on another branch; the change takes effect in a clone after the
  merge to `main` and a `git pull`. After changing a rule that the hook enforces, check the version on `main` and
  run the hook's self-test.
- Proof (facts, checked 2026-12-09): `git show 91bcefd:.claude/hooks/guard-git.cjs | grep -c "return 'gh pr create'"`
  prints 1 (the old hook blocked it); the same on `main` prints 0; `git log --oneline -1 main --
  .claude/hooks/guard-git.cjs` shows `edd6737` (PR #9); `node .claude/hooks/guard-git.test.cjs` ends with
  "all passed". Missing: the owner confirmed this is the meaning of "guard hook not on main"; if it meant
  something else (for example that the hook is not applied to `main` at all), this entry is wrong.
- Applies to: `.claude/hooks/`, `.claude/settings.json`, `.claude/rules/git-workflow.md`.

### LL-001 · Millimetre sizes travel as decimal strings (D55)
- Status: VERIFIED · Date: 2026-12-09 · Source: decision D55 in `docs/00-decisions.md`
- Lesson: The sample catalog has 1.2 mm sheets and 19.05 mm pipes, so integer millimetres lose data. The API sends
  `size_mm` and `thickness_mm` as decimal strings with at most 2 decimals; quantities are decimal strings with at
  most 3. No float is ever sent. The database column type is chosen in A3 (for example `numeric(6,2)`).
- Proof (checked 2026-12-09): D55 is row 66 of `docs/00-decisions.md`; `backend/app/schemas/common.py` defines
  `Millimetres` with the pattern `^\d{1,5}(\.\d{1,2})?$` and `Quantity` with `^\d{1,9}(\.\d{1,3})?$`; that
  pattern appears 10 times in `docs/openapi.json`; `uv run pytest ../tests/unit -k "a0_15 or sample_catalog or
  a0_03"` gave 46 passed (the A0-15 quantity and size cases, `test_sample_catalog.py`).
- Applies to: `docs/API.md`, `docs/DATABASE.md` (A3 settles the column), `frontend/shared` client.

## Errors and fixes (L)

### L-023 · A test that updates the settings row changes nothing, because the test database starts without one
- Date: 2026-12-18 · Milestone: A6 · Tags: #pytest #settings #fixtures
- Error / symptom: `AssertionError: assert '9784656493' not in 'LAKSHMI ENT...'` after `api.sql("update settings set show_phone = false")`; no error from the update itself
- Where: `tests/integration/test_a6_settings.py` (PDF switch cases), also a DB check that "did not raise"
- Root cause: the `api` fixture in `tests/integration/conftest.py` deletes the `settings` row before every test. An `update` on a table with no row changes 0 rows and passes silently. The row only comes back on the first call that reads it (`GET /api/settings`, a PDF).
- Fix: call `GET /api/settings` first (or `insert` the row) before updating it in a test.
- Prevention: tests A6-14, A6-20, A6-21 do this on purpose; check that a SQL `update` in a test touched a row.
- Seen again:

### L-022 · `op.drop_constraint` doubles the `ck_` prefix because the naming convention is applied twice
- Date: 2026-12-18 · Milestone: A6 · Tags: #alembic #naming-convention #postgres
- Error / symptom: `constraint "ck_settings_ck_settings_auto_delete_days_range" of relation "settings" does not exist`
- Where: `alembic downgrade` of `0008_settings_display` (and every test that downgrades through it)
- Root cause: the metadata naming convention turns the short name `auto_delete_days_range` into `ck_settings_auto_delete_days_range` on create, and does the same to the full name on drop, so passing the full name gives a doubled prefix.
- Fix: `op.drop_constraint("auto_delete_days_range", "settings", type_="check")`, the same short name as `create_check_constraint`.
- Prevention: the migration up/down/up tests (A1-02, A2-23, A3-21, A4-56, A5-42, A6-12).
- Seen again:

### L-021 · Models and migration "differ" because of Procrastinate tables and an unindexed model
- Date: 2026-12-17 · Milestone: A6 · Tags: #alembic #procrastinate #sqlalchemy
- Error / symptom: `AssertionError: models and migration differ: [('remove_index', Index('idx_procrastinate_jobs_worker_not_null', ...`, then `('remove_index', Index('ix_job_runs_job_started_at', ...`
- Where: `tests/integration/test_a2_schema.py::test_a2_23_models_match_the_migration` and `test_a3_schema.py::test_a3_21_...`
- Root cause: Migration 0007 installs the Procrastinate tables, which have no ORM models, so `compare_metadata` reports them as extra. The `job_runs` index was in the migration but not in the model.
- Fix: `ignore_procrastinate` in `app/db.py` is the `include_object` of `alembic/env.py` and of both schema tests; the model got `Index("ix_job_runs_job_started_at", ...)`.
- Prevention: the two schema tests above; every new index goes in the model and the migration.
- Seen again:

### L-020 · Downgrade leaves a Procrastinate type, so the next upgrade fails
- Date: 2026-12-17 · Milestone: A6 · Tags: #alembic #procrastinate #postgres
- Error / symptom: `asyncpg.exceptions.DuplicateObjectError: type "procrastinate_lock_mode" already exists`
- Where: `uv run alembic upgrade head` right after `alembic downgrade -1` from 0007_settings_jobs
- Root cause: the downgrade dropped two named enum types, but the Procrastinate schema also makes `procrastinate_lock_mode` (enum) and `procrastinate_job_to_defer_v2` (composite).
- Fix: the downgrade drops every `procrastinate_*` table, function and enum or composite type by name pattern (`DROP_PROCRASTINATE` in `0007_settings_jobs.py`). If a database is already half-cleaned: `drop type if exists procrastinate_lock_mode, procrastinate_job_to_defer_v2 cascade;`
- Prevention: `test_a6_12_the_ops_migration` (downgrade, check nothing named procrastinate is left, upgrade, same schema).
- Seen again:

### L-019 · Applying the Procrastinate schema from an Alembic migration
- Date: 2026-12-17 · Milestone: A6 · Tags: #alembic #procrastinate #sqlalchemy
- Error / symptom: the schema is about 23 000 characters of SQL with `$$` function bodies; `op.execute` through the asyncpg dialect refuses several statements in one call.
- Where: `backend/alembic/versions/0007_settings_jobs.py`
- Root cause: SQLAlchemy prepares each statement; asyncpg cannot prepare a multi-statement string. Splitting on `;` breaks the `$$` bodies.
- Fix: send the whole text to the driver connection: `await_only(op.get_bind().connection.driver_connection.execute(SchemaManager.get_schema()))`.
- Prevention: `test_a6_12_the_ops_migration` runs the migration up, down and up on the `_test` database.
- Seen again:

### L-018 · PDF table runs over the footer when every row has a rule
- Tags: `#pdf`
- Error: `assert (330.70866141732284 + 607.7480314960629) <= 933.5433070866143`
- Where: A4-29, quotation PDF pages with 16 rows
- Root cause: with collapsed borders the 0.1 mm rule under each row adds to its height, 1.6 mm over 16 rows.
- Fix: take the rules (and cell padding) off the room before dividing it by the rows (`_shrunk_mm`).
- Prevent: A4-29 (nothing crosses the footer)

### L-017 · A text-extraction test passes although the PDF cuts the text off
- Tags: `#pdf` `#pytest`
- Error: none; a long customer name was visibly cut at `SRI VENKATESHWARA ENGINEERING AND F` while tests could pass
- Where: quotation PDF (A4), found by review
- Root cause: `overflow: hidden` only clips what is drawn; the clipped text stays in the PDF and `pypdf` returns it.
- Fix: no clipping; wrap long names in a smaller size. Check where the WeasyPrint boxes land, not only the text.
- Prevent: A4-60 (box positions), A4-59 (whole numbers as words)

### L-016 · A concurrency test that cannot fail: every request shared one customer
- Tags: `#pytest` `#postgres`
- Error: none; A4-09 passed with a counter that had no lock
- Where: quotation numbering (A4), found by review
- Root cause: all 20 saves upserted the same customer row first, so they queued before reaching the counter.
- Fix: give each parallel request its own phone. Make sure a race test shares only the thing under test.
- Prevent: A4-09

### L-015 · WeasyPrint draws a fixed footer in the wrong place on page 2
- Tags: `#pdf`
- Error: none; footer values were drawn over the table header on later pages and missing on page 1
- Where: quotation PDF template (A4)
- Root cause: in a `position: fixed` box, a table, a box placed with `bottom`, or a later line of a nested block is
  misplaced when the box is repeated.
- Fix: place the footer with `top`, and give every line its own absolutely placed block.
- Prevent: A4-28 and A4-29 render several pages; look at a rendered multi-page PDF after changing the template.

### L-014 · The 2 s PDF timing test fails only in the full suite
- Tags: `#pdf` `#pytest`
- Error: `assert (11567.945586748 - 11565.873792612) < 2`
- Where: `tests/integration/test_a4_pdf.py` (A4-35), API image on Docker Desktop
- Root cause: one timing swings between 1 and 3 s when the machine is busy; multi-page PDFs were also laid out twice.
- Fix: plan the pages before layout (one pass) and time the median of five renders.
- Prevent: A4-35

### L-013 · The app does not start after the seed catalog changes: KeyError on a product slug
- Date: 2026-12-10 · Milestone: A3 · Tags: #api #pytest
- Error / symptom: `KeyError: 'ss-304-pvd-gold-mirror-sheet'` on import of `app.main` (and so in `export_openapi.py` and every test)
- Where: `backend/app/mock/data.py`, the sample quotation lines
- Root cause: the mock builds its data from `backend/scripts/data/sample_catalog.json` and names some products by slug
- Fix: point the mock at a slug that exists in the new file
- Prevention: `test_a3_45_the_dummy_catalog_content` keeps the pinned slugs; before renaming a slug, search for it in `backend/app/mock` and `tests`
- Seen again:

### L-012 · MissingGreenlet after a rollback; a race test that sleeps may never reach the race
- Date: 2026-12-09 · Milestone: A3 · Tags: #sqlalchemy #pytest #ci
- Error / symptom: `sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called; can't call await_() here` in `DELETE /api/categories/{id}` when a product was inserted at the same moment; CI failed `test_a3_24_delete_waits_for_a_product_inserted_at_the_same_time`, the same test passed locally three times
- Where: `backend/app/routes/catalog_api.py` `delete_category`, the `except IntegrityError` path that re-counts after `db.rollback()`
- Root cause: (1) `rollback()` expires every loaded object even with `expire_on_commit=False`, and an async session cannot reload `row.id` lazily, so reading it after the rollback raised. (2) The test waited a fixed 0.5 s before committing the other transaction, so locally the delete often had not reached the database yet and the failing path never ran; on CI it did.
- Fix: read the id into a local (`cid = row.id`) before anything can roll back; the test now waits until `pg_locks` shows a lock that is not granted (the delete is really blocked) before it commits
- Prevention: the deterministic wait in `test_a3_24_*` (mutation-checked: it fails without the fix); never read an ORM attribute after `rollback()` in async code; do not use `sleep` to order a race in a test, wait for the condition
- Seen again:

### L-011 · Phone photos refused: Pillow reports some JPEGs as MPO
- Date: 2026-12-09 · Milestone: A3 · Tags: #api #s3 #android #ios
- Error / symptom: `400 validation_failed` with field `file` "must be a JPEG, PNG or WebP picture" for a normal camera JPEG (found in review; `MpoImageFile.format == "MPO"`)
- Where: `backend/app/images.py`, the allowed-format check on `img.format`
- Root cause: a JPEG with extra pictures attached (the multi-picture format many phone cameras write) is identified as `MPO`, not `JPEG`
- Fix: allow `MPO` and re-encode; the output keeps only the first picture
- Prevention: `test_a3_30_multi_picture_jpeg_is_accepted` and `test_a3_30_multi_picture_jpeg_upload` (case A3-30)
- Seen again:

### L-010 · IntegrityError escapes a try around commit: 500 instead of 400 for a duplicate slug
- Date: 2026-12-09 · Milestone: A3 · Tags: #sqlalchemy #api #postgres
- Error / symptom: `sqlalchemy.exc.IntegrityError: duplicate key value violates unique constraint "uq_products_slug"` raised out of `POST /api/products` (500)
- Where: `backend/app/routes/catalog_api.py` `create_product`; `test_a3_11_product_validation`
- Root cause: `db.flush()` (needed for the product id before the variants) ran outside the `try` that mapped the constraint error; the unique check happens at flush, not at commit
- Fix: put the flush inside the `try` and map `uq_products_slug` (and database data errors) to 400 `validation_failed`
- Prevention: the duplicate-slug case in `test_a3_11_product_validation`; map database errors wherever a statement can reach the database (flush, commit)
- Seen again:

### L-009 · SELECT ... FOR UPDATE returns stale values for a row already loaded in the session
- Date: 2026-12-09 · Milestone: A2 · Tags: #sqlalchemy #postgres #auth
- Error / symptom: six parallel wrong-password attempts on `POST /api/auth/change-password` all read `failed_login_count` 0 and all wrote 1, so the 5-failure lockout never triggered (found in review; reproduced with a SQLAlchemy script: `after locked reselect n = 0 (db is 4)`)
- Where: `backend/app/routes/auth.py`, `backend/app/routes/users.py`, `backend/app/auth/service.py`; the request guard had already loaded the same `User` row in the session
- Root cause: SQLAlchemy returns the object already in the session's identity map and does not overwrite its attributes with the freshly locked row unless asked; `expire_on_commit=False` keeps the old values after a commit too
- Fix: `.execution_options(populate_existing=True)` on every `select(...).with_for_update()` that may hit a row loaded earlier in the request
- Prevention: `test_a2_30_parallel_wrong_attempts_still_lock_the_account` (fails without the option) and `test_a2_33_a_stale_actor_row_is_not_trusted`; use `populate_existing` for any lock-then-decide code
- Seen again:

### L-008 · asyncpg "cache lookup failed for type" after a migration down and up
- Date: 2026-12-09 · Milestone: A2 · Tags: #alembic #postgres #sqlalchemy #pytest
- Error / symptom: `asyncpg.exceptions.InternalServerError: cache lookup failed for type 17971` (shown as `sqlalchemy.exc.InternalError`) on an INSERT into a table with an enum column
- Where: `uv run pytest ../tests/unit ../tests/integration`, a test after `test_a1_02_migrate_up_down_up` or `test_a2_23_schema_up_down_up`; passes when run alone
- Root cause: those tests run `alembic downgrade base` and `upgrade head`, which drops and recreates the enum types with new OIDs, while the session-wide test engine keeps pooled asyncpg connections that cached the old type OIDs
- Fix: `await test_engine.dispose()` at the end of every test that runs migrations, so the pool reconnects with fresh type information
- Prevention: the comment and the dispose call in both tests; any new test that downgrades or upgrades the schema must do the same
- Seen again: 2026-12-10 (A4-56, A4-70)

### L-007 · SeaweedFS buckets missing in CI; list_buckets empty
- Date: 2026-12-08 · Milestone: P0 · Tags: #docker #seaweedfs #s3 #ci
- Error / symptom: CI `docker` job failed with `container lakshmi-s3-1 is unhealthy`, then at
  "Buckets exist" (`s3-init` logs had no bucket names). Locally, `list_buckets()` returned `[]`
  although `weed shell` had created `lakshmi-catalog` and `lakshmi-private`.
- Where: `infra/docker-compose.yml` (`s3`, `s3-init`), `.github/workflows/ci.yml`, S3 tests.
- Root cause: (1) the master answered before the filer and S3 port were up, so the healthcheck
  and the one-shot `s3-init` ran too early; `weed shell ... || true` hid the failure.
  (2) SeaweedFS lists only buckets owned by the calling identity; buckets made by `weed shell`
  have no owner.
- Fix: `s3` healthcheck requires master, filer (:8888) and S3 (:8333) to answer; `s3-init`
  retries create+list until both buckets show and exits 1 otherwise (no `|| true`); tests use
  `head_bucket` instead of `list_buckets`.
- Prevention: P0-01 and P0-14 (`tests/integration/test_s3_roundtrip.py`, run in the CI docker job).
- Seen again: —

### L-006 · Scripts cannot import the app package
- Date: 2026-12-08 · Milestone: P0 · Tags: #setup #uv
- Error / symptom: `ModuleNotFoundError: No module named 'app'`
- Where: `uv run python scripts/export_openapi.py` (and `scripts/seed.py`) in `backend/`.
- Root cause: Python puts the script's own folder (`scripts/`) on the path, not `backend/`, and
  the project was not installed into the virtual environment (`package = false`).
- Fix: make the backend an installable package (`[build-system]` hatchling,
  `[tool.hatch.build.targets.wheel] packages = ["app"]` in `backend/pyproject.toml`), then
  `uv sync`. The Dockerfile runs `uv sync --locked --no-dev` again after `COPY . .`.
- Prevention: CI runs `scripts/seed.py` and `scripts/export_openapi.py --check`.
- Seen again: —

### L-005 · tsc: referenced project may not disable emit
- Date: 2026-12-08 · Milestone: P0 · Tags: #typescript #npm
- Error / symptom: `error TS6310: Referenced project '.../frontend/shared' may not disable emit.`
- Where: `npm run typecheck` with `tsc -b` and project references to `frontend/shared`.
- Root cause: project references need `composite` projects that emit; the base config sets
  `noEmit` because Vite does the build.
- Fix: no project references. Each app imports `@lakshmi/shared` as an npm workspace and
  `npm run typecheck` runs `tsc -p shared && tsc -p staff && tsc -p web`.
- Prevention: P0-03 runs `npm run typecheck` in CI.
- Seen again: —

### L-004 · Playwright cannot find @playwright/test for tests in tests/e2e
- Date: 2026-12-08 · Milestone: P0 · Tags: #playwright #npm
- Error / symptom: `Error: Cannot find module '@playwright/test'` at `tests/e2e/web/smoke.spec.ts:1`, then `Error: No tests found`
- Where: `npm run test:e2e` in `frontend/` with `testDir: '../tests/e2e'`.
- Root cause: Node resolves imports from the test file's folder upward; `tests/e2e` has no
  `node_modules` (they live in `frontend/node_modules`).
- Fix: `tests/e2e/tsconfig.json` maps `@playwright/test` to
  `../../frontend/node_modules/@playwright/test` through `compilerOptions.paths` (Playwright
  honours tsconfig paths).
- Prevention: P0-06 smoke tests in CI.
- Seen again: —

### L-003 · pytest ignores backend/pyproject.toml settings (async fixtures fail)
- Date: 2026-12-08 · Milestone: P0 · Tags: #pytest
- Error / symptom: `requested an async fixture 'test_engine', with no plugin or hook that handled it` and `PytestUnknownMarkWarning: Unknown pytest.mark.smoke`
- Where: `uv run pytest ../tests/unit ../tests/integration` from `backend/`.
- Root cause: pytest looks for its config next to the test paths and upward (`tests/`, repo
  root), never in `backend/`, so `asyncio_mode = auto` and the markers were not loaded.
- Fix: pytest settings live in `tests/pytest.ini`.
- Prevention: P0-04 and P0-05 run through the same command in CI.
- Seen again: —

### L-002 · MinIO image no longer on Docker Hub
- Date: 2026-12-08 · Milestone: P0 · Tags: #docker #minio #seaweedfs #s3
- Error / symptom: `Error response from daemon: pull access denied for minio/minio, repository does not exist or may require 'docker login'`
- Where: `docker compose -f infra/docker-compose.yml up -d` / `docker pull minio/minio:latest`.
- Root cause: MinIO stopped publishing community images in October 2025 and archived the project
  in April 2026.
- Fix: run SeaweedFS's S3 server instead (`chrislusf/seaweedfs`, `server -s3`, port 8333) with a
  one-shot `s3-init` service that creates the buckets (ADR 0008, D53).
- Prevention: CI `docker` job starts the Compose stack and checks the buckets on every push.
- Seen again: —

### L-001 · Integration tests fail: test database does not exist (example)
- Date: 2026-12-07 · Milestone: example (written before coding, to show the format) · Tags: #pytest #postgres #docker
- Error / symptom: `asyncpg.exceptions.InvalidCatalogNameError: database "lakshmi_test" does not exist`
- Where: `uv run pytest ../tests/integration` right after `docker compose up` on a fresh machine.
- Root cause: the PostgreSQL container only creates the main database; the test database is
  never created.
- Fix: add `infra/postgres-init/01-create-test-db.sql` (`CREATE DATABASE lakshmi_test;`), mount it
  at `/docker-entrypoint-initdb.d/` in `infra/docker-compose.yml`, then
  `docker compose -f infra/docker-compose.yml down -v && docker compose -f infra/docker-compose.yml up -d`.
- Prevention: case P0-04 checks both databases exist; integration tests refuse to run unless the
  database name ends in `_test`.
- Seen again: —
