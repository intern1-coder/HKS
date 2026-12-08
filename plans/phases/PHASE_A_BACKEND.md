# Phase A: Backend, data and business rules

Owner: devvvv (GitHub `intern1-coder`). Reviewer: project lead (independent review for A4, A5).
Counterparts: Phase B (staff app), Phase C (website). Source of truth: `docs/API.md`,
`docs/DATABASE.md`, `docs/BUSINESS_RULES.md`, `docs/SECURITY.md`, `docs/00-decisions.md`,
`traceability.csv`. Works only in the backend lane (`.claude/rules/git-workflow.md`).
Test cases: `tests/cases/PHASE_A_BACKEND.md`.

Stack: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x async + Alembic, PostgreSQL 16,
boto3 (S3, SeaweedFS locally), Procrastinate, `uv` (ADR 0005). PDFs: WeasyPrint + Jinja2 templates
(ADR 0007); quotation PDF in A4, bill PDF in A5.

## Rules that never bend
- Money integer paise, weight integer grams; no floats anywhere.
- The server is authoritative: totals, numbers, timestamps, status changes, permissions.
- Every route checks exactly one permission before validation and side effects.
- Every quotation change writes an event; bills are frozen snapshots, never edited.
- Open decision → safe default from `00-decisions.md`, never a guess.
- No real customer data in seed, fixtures or logs. No live external calls in tests.

## Step A0: Contract first (unblocks Phase B)
1. Minimal FastAPI app (boots, serves `/api/health`) with every endpoint in `docs/API.md` stubbed
   behind `MOCK_API=true`, returning realistic synthetic data and the common error shape
   (including the 4xx errors).
2. Export the OpenAPI schema to `docs/openapi.json` (`scripts/export_openapi.py`, CI checks it).
3. `docker compose up` brings up PostgreSQL 16 and SeaweedFS; complete `.env.example` (names only).
4. Synthetic fixture factory in `tests/fixtures`, and the first golden rule cases in
   `tests/fixtures/rules/*.json` (from `plans/ACCEPTANCE_CASES.md`).

Generating the schema needs a running FastAPI app, so A0 starts with a small part of A1 (the app
skeleton). The rest of A1 follows.

Exit: Phase B can build every screen against mocks with no backend work pending.

## Milestones

| # | Scope | FR / NFR | Exit gate |
|---|---|---|---|
| A1 | FastAPI skeleton finished: `uv` lock, pydantic-settings config validation, error handler, async SQLAlchemy engine, Alembic set up, integration test harness against Docker PostgreSQL (`_test` database only), CI (ruff, mypy, pytest, OpenAPI check) | NFR-05 | boots; health 200; migrate up/down/up; lint/type/test green |
| A2 | `users`, `sessions`, Argon2 login/logout, cookie + CSRF, lockout, permissions catalogue in `domain/permissions.py`, `/me`, `/users` (create, role, deactivate, reset, last-owner guard), `quotation_events` table with insert-only trigger | FR-01–03 | auth, CSRF, lockout and permission cases Pass (401/403/423 negatives) |
| A3 | Catalog models and migration, category seed from `PRODUCT_CATALOG.md`, CRUD API, image upload to S3 (SeaweedFS) with resize, public catalog endpoints (no rates) | FR-10–14 | catalog cases Pass; public endpoints never return rates |
| A4 | `backend/app/domain` quotation rules (units, kg.gm, amounts, totals, statuses, expiry); customers; counters and numbering; `PUT /quotations/{id}` idempotent with `version`; confirm, approve, cancel; events; list/search; quotation PDF (`backend/app/pdf`, template per `docs/pdf/quotation/README.md`) | FR-20–26, 30–31, 40–42, 50–53, 60–61, 80–82, NFR-04 | golden money cases exact to the paisa; concurrency test: no duplicate numbers; independent review |
| A5 | `bills` (draft/issued/cancelled), `bill_items`, `bill_events`; Make bill (copy lines), direct bill drafts (D47), `PUT /bills/{id}` with weights, issue (number, snapshot, stored PDF, quotation → billed), cancel, discard; bill PDF (layout per `docs/pdf/bill/README.md`), amount in words (Indian system) | FR-70–79 | bill cases Pass incl. all 409s; independent review |
| A6 | Procrastinate set up (worker container, periodic tasks); `purge_unapproved_quotations` + `job_runs`; `/dashboard`; `/settings` | FR-85–87 | purge case with a 16-day and a 14-day fixture Pass; task idempotent |
| A7 | Enquiries (`POST /api/public/enquiries` with Turnstile + rate limit), inbox API, convert, `notify_new_enquiry` push task (pywebpush), CSV export, `weekly_export` task, `rebuild_website` hook task | FR-90–92, NFR-06 | enquiry cases Pass with Turnstile and push mocked |
| A8 | Sync hardening: outbox replay tests (same request 3×, out of order, stale version), `/health` latency budget | FR-110–113 (server side) | replay and conflict cases Pass |
| A9 | Reports (owner and accountant, D51): `/reports/summary`, `/items`, `/bills` from issued bill snapshots and quotation statuses; presets in IST; landscape PDF template; Excel via openpyxl | FR-95–99 | report cases Pass; totals equal bill snapshots to the paisa |

## Definition of done per milestone
Cases written first and all Pass; commands and results in `PROGRESS.md`; FR IDs updated in
`traceability.csv` with evidence; Alembic migration has a working downgrade and notes; `docs/API.md` and
`docs/openapi.json` match; one branch `backend/<milestone>-<slice>` (no pull request).

## Hand-offs to Phases B and C
- Any API change → update `docs/API.md`, the mock stubs and the regenerated `docs/openapi.json` in
  the same branch, and
  say so in the branch report.
- The apps display server values. If the UI needs a value the API lacks, add it here, never
  compute it in the browser.
