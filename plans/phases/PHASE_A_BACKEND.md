# Phase A: Backend, data and business rules

Owner: devvvv (GitHub `intern1-coder`). Reviewer: project lead (independent review for A4, A5).
Counterparts: Phase B (staff app), Phase C (website). Source of truth: `docs/API.md`,
`docs/DATABASE.md`, `docs/BUSINESS_RULES.md`, `docs/SECURITY.md`, `docs/00-decisions.md`,
`traceability.csv`. Works only in the backend lane (`.claude/rules/git-workflow.md`).
Test cases: `tests/cases/PHASE_A_BACKEND.md`.

## Rules that never bend
- Money integer paise, weight integer grams; no floats anywhere.
- The server is authoritative: totals, numbers, timestamps, status changes, permissions.
- Every route checks exactly one permission before validation and side effects.
- Every quotation change writes an event; bills are frozen snapshots, never edited.
- Open decision → safe default from `00-decisions.md`, never a guess.
- No real customer data in seed, fixtures or logs. No live external calls in tests.

## Step A0: Contract first (unblocks Phase B)
1. `packages/contracts`: Zod schemas and types for every endpoint and the error shape in `docs/API.md`.
2. MSW handlers returning realistic synthetic data for every endpoint, including the 4xx errors.
3. Fixture factory in `tests/fixtures` shared by unit, integration and e2e tests.

Exit: Phase B can build every screen against mocks with no backend work pending.

## Milestones

| # | Scope | FR / NFR | Exit gate |
|---|---|---|---|
| A1 | `packages/db` (Drizzle, migrations, seed), `packages/api` skeleton, route mounting in `apps/staff/app/api`, `/health`, error handling, integration test harness on local Supabase | NFR-05 | boots; health returns 200; lint/type/test green |
| A2 | `profiles`, Supabase Auth verification, permissions catalogue, `/me`, `/users` (invite, role, deactivate, last-owner guard), `quotation_events` table | FR-01–03 | auth and permission cases Pass (403/401 negatives) |
| A3 | Catalog tables, category seed from `PRODUCT_CATALOG.md`, CRUD API, signed image uploads, public catalog functions (no rates) for the website | FR-10–14 | catalog cases Pass; public functions never return rates |
| A4 | `packages/core` quotation rules (units, kg.gm, amounts, totals, statuses, expiry); customers; counters and numbering; `PUT /quotations/{id}` idempotent with `version`; confirm, approve, cancel; events; list/search; `/deliveries` | FR-20–26, 30–31, 50–53, 60–61, 80–82, NFR-04 | golden money cases exact to the paisa; concurrency test: no duplicate numbers; independent review |
| A5 | Weights, loaded flags, deliver; `bills` table, `POST /quotations/{id}/bill`, `cancel`, snapshot, lock rules | FR-62–64, 70–74 | bill cases Pass incl. all 409s; independent review |
| A6 | `pg_cron` purge + `job_runs`; `/dashboard`; `/settings` | FR-85–87 | purge case with a 16-day and a 14-day fixture Pass |
| A7 | Enquiries (`/api/enquiry` on web with Turnstile + rate limit), inbox API, convert, Web Push, CSV export, weekly export job | FR-90–92, NFR-06 | enquiry cases Pass with Turnstile and push mocked |
| A8 | Sync hardening: outbox replay tests (same request 3×, out of order, stale version), `/health` latency budget | FR-110–113 (server side) | replay and conflict cases Pass |

## Definition of done per milestone
Cases written first and all Pass; commands and results in `PROGRESS.md`; FR IDs updated in
`traceability.csv` with evidence; migration has forward/rollback notes; `docs/API.md` and
contracts match; one PR from `backend/<milestone>-<slice>`.

## Hand-offs to Phases B and C
- Any API change → update `docs/API.md` and `packages/contracts` (and mocks) in the same PR, and
  say so in the PR description.
- The apps display server values. If the UI needs a value the API lacks, add it here, never
  compute it in the browser.
