# Progress

Newest entry first. Record date, milestone, FR IDs, changed files, the exact commands run and
their results, blockers, reviewer and next step (format: `tests/AGENT_RUNBOOK.md` §5).
This file is how the next developer or Claude session knows where things stand.

## Current status

| Step | Milestone | State | Next |
|---|---|---|---|
| 0 | Decisions with owner | D30 (quotation format) and D34 (PDFs) decided; D36, D37, D39, D40, D42 answered; D38 (item list), D10, D16 open; D41 answered ("(Edited)"); hosting (D22, D23, D28, D33) deferred to the deployment phase (D54); bill format D31 received | Answer D36–D41 |
| 1 | P0 Foundations | Built and independently re-tested on `p0/setup` (2026-12-08): 13 of 15 cases Pass, P0-09 and P0-12 deferred to the deployment phase (D54). D53 / ADR 0008 accepted | Developer: run the branch locally, then merge; next A0 on `p1/mock-api` |
| 2 | A0 Contract and mock API | Built on `p1/mock-api` (2026-12-09): 15 of 15 cases Pass; CI green (run 48256284275, all three jobs); two independent reviews, second approved | Developer: run the branch locally, then merge. Next: A1 on `p2/auth-shell`, cut from `p1/mock-api` |
| 3a | A1 Backend skeleton | Built on `p2/auth-shell` (2026-12-09): 6 of 6 cases Pass locally; verifier approved | Developer: confirm scope, then A2 |
| 3b | A2 Auth, roles, users, change password | Built on `backend/a2-auth` (2026-12-09): 37 of 37 cases Pass; three reviews, findings fixed | Developer: run locally, merge. Next A3 (`p3/catalog`) or B1/B2 |
| 4 | A3 Catalog API | Built on `p3/catalog`; images removed and editing added (2026-12-10): 39 cases Pass, 6 Removed; verifier review, findings fixed | Developer: run locally, merge. Next A4 or B3 |
| 5 | A4 Quotations | Built on `p4/quotations` (2026-12-10): 75 cases Pass (A4-74, A4-75 added 2026-12-11 in the PR 12 review); final review of the whole branch approved it, with open findings | Developer: answer the questions in the A4 entries, run locally, merge. Next A5 or B4 |
| 6 | A5 Bills | Built on `p5/bills` (2026-12-17): 45 of 45 cases Pass; independent `verifier` review approved the code, no blockers | Developer: answer the questions in the A5 entry, run locally, merge. Next B5 or A6 |
| 6b | PDF templates (D61) | Built on `p10/pdf-templates` (cut from `main`, 2026-12-18): PDF-01 to PDF-13 Pass; A4-27, A4-29, A5-15, A5-16, A5-45 updated for the new rules | Owner: confirm D61 (bill 12 rows on page 1, not 18; a single page numbered too; logo is a picture, D40). Developer: run locally, merge |
| 7 | A6 Jobs, dashboard, settings | Built on `p6/dashboard-settings` (2026-12-17, D60 applied 2026-12-18): A6-01 to A6-22 Pass; no independent review (no money code); the next-morning UAT check is not done | Developer: run the worker locally, do the A6 UAT row, merge. Next B5 or B6 |

## Branch chain

Each branch is cut from the one before it, so every phase builds on tested work. Agents push the
branch and report it; they open no pull requests. The order follows `plans/IMPLEMENTATION.md`
(it differs from the first chain suggested, which put auth before the mock API and listed
quotation PDFs, reports and the website as separate numbered phases).

| # | Branch | Milestones | From |
|---|---|---|---|
| 1 | `p0/setup` | P0 foundations | `main` |
| 2 | `p1/mock-api` | A0 contract stubs, `docs/openapi.json`, typed client | `main` (P0 merged as #6) |
| 3 | `p2/auth-shell` | A1 backend skeleton (merged as #9) | `main` (A0 merged as #8) |
| 4 | `backend/a2-auth` | A2: auth, roles, users, change password | `main` (A1 merged as #9) |
| 5 | `p3/catalog` | A3, B3: catalog API, storage, screens | `main` (after A2 is merged) |
| - | staff app branch (name not chosen yet) | B1, B2: staff app shell, PWA install, login, users screen | `main` (after A2 is merged) |
| 6 | `p4/quotations` | A4, B4: quotation rules, numbering, PDF, screens | `p3/catalog` |
| 7 | `p5/bills` | A5, B5: bill drafts, issue, cancel, bill PDF | `p4/quotations` |
| 8 | `p6/dashboard-settings` | A6, B6 (part): purge job, dashboard, settings, go-live pilot | `p5/bills` |
| 9 | `p7/enquiries-offline` | A7, A8, B6, B7: enquiries, push, CSV, sync, offline outbox | `p6/dashboard-settings` |
| 10 | `p8/reports` | A9, B8: owner and accountant reports | `p7/enquiries-offline` |
| 11 | `p9/website` | C1–C6: marketing website | `p8/reports` |

## 2026-12-19 — PDF templates, step 2: logo, quotation last page, bill rows, added items (`p10/pdf-templates`)

Done, at the developer's request (decisions D61 and D62 in docs/00-decisions.md; the owner is to confirm both):
- **Logo.** The owner's logo (`docs/Lakshmi Enterprises Logo.png`) is cropped and shrunk to
  `backend/app/pdf/assets/logo.png` (420 px, 127 KB) and `LOGO_FILE` in `backend/app/pdf/layout.py` points to it. It
  prints in the header of the quotation (between the company box and the title) and of the bill (where the drawn LE
  monogram was). The no-images rule (D40) is relaxed for this one file.
- **Quotation last page.** It now also prints the amount in words and "Thank You!" (with Terms & Conditions), on the
  last page only. This takes room: a one-page quotation now holds 6 lines (was 7); 7 to 12 lines are two pages.
- **Bill.** Labelled "BILL" (Bill No., Bill Date; file `Bill-LE-B-0001.pdf`). Rows: 12 on page 1, up to 16 on later
  pages; the allowed range of `ROWS_ON_LATER_PAGES` is now 16 to 18 (it was 15 to 18).
- **Added items and the star (D62).** Rule written first in `docs/BUSINESS_RULES.md` 5a and `docs/API.md`. Every
  quotation line and bill line has `item_status` (`approved` or `pending`; migration `0009_item_status`). A line
  without a catalogue product is an added item: saved by the owner it creates a catalogue product (category "New
  items", not published) and is approved; saved by sales or office it stays on the document as `pending`, not in the
  catalogue. New permission `items.approve` (owner) and two endpoints, `POST /quotations/{id}/items/{itemId}/approve`
  and `POST /bills/{id}/items/{itemId}/approve` (bill drafts only): approving makes the catalogue product and clears
  the star. Pending lines print a ★ after the description and the last page carries the note. Manual free-text entry
  is the same thing, so it follows the same rule. Bills copy the status from the quotation line; an issued bill is
  frozen with the statuses it had.
- Tests: PDF-14 to PDF-18 and ITEM-01 to ITEM-14 added; changed for the new rules: A4-27, A4-28, A4-29, A4-31, A4-33,
  A4-71, A4-72, A5-15, A5-16, A5-45 and the "only one image" checks (now: only the logo, once per page).
  Mock API and the contract tests know the two new operations.

Flagged: the approval of an added item is not written to the event log (the event type lists would need a
migration); the owner may want a different category or a review screen for new items; "★ = item catalogue mein
approved nahi; owner verified item list ke liye bina star." is printed exactly as the developer wrote it (Hindi in
Latin letters, on customer PDFs).

Commands (PostgreSQL 16 and SeaweedFS from Compose on port 55432; the test database was dropped and rebuilt for
migration 0009):
- `ruff check`, `ruff format --check`, `mypy app`, `export_openapi.py --check`: clean. `npm run check:api`, lint,
  typecheck and Vitest (7): pass.
- Unit and integration `-m "not s3 and not live"` in the API-image container (Pango, `REQUIRE_PDF=1`): 688 passed.
  An earlier run of the PDF files found the old-rule tests listed above and one test that looked for "GST" inside
  the logo's base64 text (the test now strips it); both fixed before this run.
- `s3 or live` (API container rebuilt): 5 passed.
- Not run on Windows: the PDF files (no Pango).
- Looked at sample PDFs (quotation and bill, with and without a pending line): logo, star, note and "BILL" print
  as intended.

Not done: the staff app screens for "Add new item" and the approve button (Phase B, `frontend/staff`); an event-log
entry for approvals; the owner's confirmation of D61 and D62.

## 2026-12-18 — PDF templates (`p10/pdf-templates`)

Done, at the developer's request (D61 in docs/00-decisions.md, asked of the owner to confirm):
- The quotation and the bill/invoice have their own templates (as before). Both now read the same row counts from
  one new file, `backend/app/pdf/layout.py`: `ROWS_ON_PAGE_1 = 12` and `ROWS_ON_LATER_PAGES = 16` (allowed 15 to 18,
  checked when the module loads). The quotation already did this; the bill had 18 rows per page and now follows it.
- Every page of both PDFs says "Page X of N", a single page ("Page 1 of 1") too.
- Totals, amount in words, "Thank You!" and Terms & Conditions are on the last page only (tests PDF-07, PDF-08).
- Logo slot: `LOGO_FILE` in `layout.py` is `None` (no file yet). Nothing is printed for the quotation and the bill keeps
  its drawn LE monogram. Set it to a PNG or SVG and both PDFs print it (tests PDF-09, PDF-10, PDF-13).
- Existing cases changed because the rules changed: A4-27, A4-29 ("Page 1 of 1"), A5-15, A5-16 and A5-45 (a 24-line
  bill is now 3 pages: 12, 11, and 1 with the totals; 40 lines are 4 pages).

Flagged: the bill's last page also holds the totals (about 58 mm), so it takes about 11 rows, and a bill that just
passes a multiple of the page size can end with one line and the totals on the last page. The owner's bill sample had
18 rows on page 1; D61 overrides it. A logo is a picture and the project rule is "no images" (D40): not enabled.

Commands (PostgreSQL 16 and SeaweedFS from Compose on port 55432):
- `ruff check`, `ruff format --check`, `mypy app`: clean.
- Unit and integration `-m "not s3 and not live"` in the API-image container (Pango, `REQUIRE_PDF=1`): 647 passed,
  1 failed (A5-16: my own test read the "07" in the date as a row number); fixed, then `test_a5_pdf.py` and
  `test_pdf_templates.py` again: 134 passed. Windows skips the PDF files (no Pango); the page-split and HTML cases
  run there.
- The test database was dropped and rebuilt once, because it held migrations from another branch.

Not done: the logo file itself; the owner's confirmation of D61; spacing a bill's last page so it never ends with one
line.

## 2026-12-17 — A6: purge job, dashboard, settings (`p6/dashboard-settings`)

Built (FR-85 to FR-87, backend only): a Procrastinate job `purge_unapproved_quotations` every day at 02:00 IST that
deletes draft, confirmed and cancelled quotations older than 15 days and bill drafts older than 15 days, never an
approved or billed quotation, a quotation with any bill, or an issued or cancelled bill; one `job_runs` row per run
(count, or the error; a failed run deletes nothing). Real `GET /dashboard` and `GET/PATCH /settings` (owner only to
change). Migration `0007_settings_jobs` (settings, job_runs, the Procrastinate schema).

Decision made with a safe default, flagged: **D60** (docs/00-decisions.md; the owner answered it on 2026-12-18, see the next entry, so the default below no longer applies). `auto_delete_days` is stored but the
delete stays at 15 days (a different value is 400), and the PDFs do not read Settings yet. `new_enquiries` is 0 until A7.

Cases: A6-01 to A6-12 Pass (evidence in `tests/cases/PHASE_A_BACKEND.md`). Errors fixed: L-019 to L-021.
Existing tests changed because dashboard and settings are now real: A0-10, A3-28, A2-33, A2-23, A3-21.

Commands (PostgreSQL 16 and SeaweedFS from Compose on port 55432):
- ruff check and format, `mypy app`, `export_openapi.py --check`, `npm run check:api`, lint, typecheck, Vitest: clean.
- unit and integration `-m "not s3 and not live"` on Windows: 495 passed, 61 skipped (PDF, no Pango here).
- PDF cases and A6 in the API-image container (Pango, `REQUIRE_PDF=1`): 101 passed. `s3 or live`: 5 passed.
- Worker started with `--profile worker`, task deferred by hand: status succeeded, one `job_runs` row.

Not done: the A6 UAT row (a seeded 16-day-old draft gone next morning, needs the worker left running); seed data
for quotations and bills; logo upload; PDFs reading Settings (D60); a verifier review.

## 2026-12-18 — A6 follow-up: owner's answer to D60 (`p6/dashboard-settings`)

Owner decided D60 (docs/00-decisions.md, now Accepted):
- `auto_delete_days` is editable in Settings, 1 to 365, default 15. The daily purge, `expires_in_days` on
  quotations and the dashboard `expiring_soon` count all use it. The old "other than 15 gives 400" rule is gone;
  the field must be a whole number, and the database has a check for 1 to 365. It has no effect on the PDFs.
- The company details (name, address, phone, email) stay fixed. Settings gets four on/off switches
  (`show_company_name`, `show_address`, `show_phone`, `show_email`, all on by default). The quotation PDF leaves
  out what is switched off, using the switches at the moment the PDF is made. A bill keeps the switches it was
  issued with (stored in its snapshot), so an issued bill never changes; snapshots from before read as all on.
- Migration `0008_settings_display` (new file; 0007 untouched): four boolean columns and the 1 to 365 check.
- API: `GET`/`PATCH /settings` carry the four switches; `docs/API.md`, `docs/DATABASE.md`,
  `docs/BUSINESS_RULES.md` section 7, `docs/openapi.json` and `frontend/shared/src/api/schema.d.ts` (regenerated,
  not hand-edited) are updated. The mock API returns the four switches as true.
- Tests: A6-05 updated (30 is now accepted); new A6-13 to A6-22 (`tests/integration/test_a6_settings.py`).
  Errors fixed: L-022, L-023.

Commands (PostgreSQL 16 and SeaweedFS from Compose on port 55432):
- `ruff check`, `ruff format --check`, `mypy app scripts/seed_demo.py`, `export_openapi.py --check`: clean.
- `npm run check:api`, lint, typecheck, Vitest (7): pass.
- Unit and integration `-m "not s3 and not live"` in the API-image container (Pango, `REQUIRE_PDF=1`): 570 passed
  and 2 failed, both test set-up mistakes (L-023); after fixing them, A6 files in the container: 28 passed.
  The same suite on Windows before that: 495 passed, 67 skipped (PDF), 10 failed because of the L-022 downgrade
  and two test mistakes; all fixed and re-run.
- `s3 or live` (API container rebuilt): 5 passed.

Not done: the GST toggle (there is no GST on these documents, D12), logo upload, switching terms or notes on or
off, the A6 UAT row (needs the worker left running overnight), the open A5 verifier findings listed above.

## 2026-12-17 — A5: bills (`p5/bills`)

What was built (FR-70 to FR-79, backend only): make a bill draft from an approved quotation, or a direct bill with no
quotation; edit the draft (lines, quantities, rates, discount, round off); enter the real weight in grams for per-kg
lines; issue the bill after the "items checked" tick; cancel an issued bill (owner, with a reason); the bill PDF in the
owner's own format (D31), with no GST wording (D12). Bill numbers are one series `LE/B/0001`, `LE/B/0002`, ... that never
resets at the new year (D13); a failed issue takes no number, so there are no gaps. An issued bill is a frozen copy: a
later change to the catalog or the quotation cannot change it. A bill draft locks its quotation; issuing sets the
quotation to `billed`; cancelling the bill sets it back to `approved`. Migration `0006_bills`, `docs/API.md`,
`docs/DATABASE.md`, `docs/openapi.json` and the typed client schema were updated on this branch.

Cases: A5-01 to A5-45 all **Pass** (evidence per case in `tests/cases/PHASE_A_BACKEND.md`). `traceability.csv` FR-70 to
FR-79 moved to In progress with the A5 evidence; B5 cases and A6-07 (the 15-day purge, built in A6) are not run.

Commands and results (PostgreSQL 16 and SeaweedFS from Compose on host port 55432 because Windows refuses port 5432;
`TEST_DATABASE_URL` pointed at it):
- `uv run ruff check . ../tests`, `uv run ruff format --check . ../tests`, `uv run mypy app`,
  `uv run python scripts/export_openapi.py --check`: clean, contract up to date.
- `uv run pytest ../tests/unit`: 218 passed.
- `uv run pytest ../tests/integration -m "not s3 and not live"` on Windows: 256 passed, 61 skipped (all PDF cases:
  Pango is not installed on this Windows host).
- The PDF cases (`test_a4_pdf.py`, `test_a5_pdf.py`) run inside a throwaway container from the API image (it has
  Pango, the repo mounted, a venv outside the repo): 86 passed.
- `uv run pytest ../tests/integration -m "s3 or live"`: 5 passed.
- `npm run check:api`, `npm run lint`, `npm run typecheck`, `npm test`: passed (Vitest 7).
- Not run: e2e (no screens changed), the phone checks (no staff screens yet; B5).

Independent review (money and bill code, `.claude/rules/git-workflow.md`): a `verifier` in a fresh context read the
code and approved it with no blockers. It confirmed integer paise and grams only, server-side totals, the number series,
the frozen snapshot, one live bill per quotation, the lock and unlock rules, role checks, migration 0006 up and down, no
tax words on the PDF, and that `docs/API.md` matches `docs/openapi.json`. Its non-blocking findings, left open for the
developer and owner:
1. Discarding a bill returns 404 before the permission check, so a user who may not discard can tell whether a bill id
   exists (`backend/app/routes/bill_api.py`, discard route). Low risk: ids are random UUIDs.
2. The bill PDF is stored in S3 before the database commit. If the commit fails, an unused file stays under
   `bills/<id>/`. Harmless (the key is unique, the number is not reused); a cleanup job could remove them later.
3. Downgrading migration 0006 puts billed quotations back to `approved` but does not restore their `locked` flag.
   This matters only when rolling back with real bills stored.
4. The A6 purge must skip issued and cancelled bills when it is built (rule recorded here so it is not forgotten).

Questions for the developer: none new. Next: B5 (staff app bill screens) or A6 (purge job, dashboard, settings).

## 2026-12-11 — A4: pre-merge review of PR 12 (`p4/quotations` at `54ca50d`)

Review of the whole branch before merge. CI on `54ca50d` green (backend, frontend, docker). Two findings fixed:
1. **Finding 1 of the final review fixed.** Saving an unlocked approved quotation with no lines or a line at rate
   0 is now 400 `validation_failed` (`items`, `items.N.rate_paise`), the same rule confirm applies. Before, such a
   quotation stayed approved with `can_make_bill: true` and a total of 0. Case A4-74 (FR-52).
2. **D41 answered by the owner on 2026-12-08** (noted under P0 below, never recorded in the register): the PDF
   prints "(Edited)" after the number of an approved quotation that was edited, not "Rev N". D41 moved to
   Accepted; `revision` is still stored and returned. Case A4-75 (FR-41).

Not blocking, left open: Kannada text prints as empty boxes (finding 2). English is the agreed language (D21),
the owner has not asked for Kannada, and adding a Kannada font is a contained change for a later branch.
Findings 3 to 8 stay open as listed below.

Commands (cloud container, PostgreSQL 16 from Compose on port 55432, Pango on the host):
- `uv run ruff check . ../tests`, `uv run ruff format --check . ../tests`, `uv run mypy app`,
  `uv run python scripts/export_openapi.py --check`: passed, contract unchanged.
- `REQUIRE_PDF=1 uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"`: 467 passed before the
  fixes; A4-74 and A4-75 failed before the fix and passed after; full run after: **469 passed**, 4 deselected.

## 2026-12-10 — A4: final review of the whole branch (`p4/quotations` at `660c5f9`)

Independent `verifier` (fresh context): **approved**, no blockers. Its runs: API image with `REQUIRE_PDF=1`
467 passed, 4 deselected; `s3`/`live` 4 passed; ruff, mypy, OpenAPI, client, lint, typecheck passed; Vitest 7.
One earlier run, with the CPU also busy rendering, showed one failure at the position of the 40-line timing
test (A4-35); the clean rerun passed. Not run by the reviewer: the Windows run and e2e (no screens changed).

Open findings, none fixed, for the developer and owner:
1. An unlocked approved quotation can be saved with no lines or a rate of 0 and stays approved.
2. Kannada text prints as empty boxes on the PDF (no font has the glyphs).
3. A 500-character note made of very wide letters, with 16 lines, pushes the terms over the footer.
4. One line with a 500-character description and a 500-character note, all wide letters, is taller than a page.
5. A 120-character name and 80-character town, all wide letters, overflow the customer block.
6. Approve takes no `version`, so it can approve content changed since the user read it.
7. The PDF route holds the share lock while it renders (3.7 s for 200 lines), so saves wait.
8. Line breaks typed in notes are not kept on the PDF.

## 2026-12-10 — A4: PDF laid out as the two reference PDFs (branch `p4/quotations`, not pushed)

Two templates, chosen by fit; differences from the references are listed in `docs/pdf/quotation/README.md`.
Superseded the same day by D59 (`660c5f9`): the final code and its results are in the A4 entry below.

## 2026-12-10 — A4: PDF rows per page and a lock on each quotation (branch `p4/quotations`, not pushed)

- **PDF (`ae487f3`):** 12 rows on page 1, 16 on each later page (`ROWS_ON_LATER_PAGES`, the owner may tune 15 to 18),
  no customer block after page 1; totals on a new page when they do not fit.
- **Lock (D58):** `quotations.locked`, migration 0005, `POST /quotations/{id}/lock`, `locked` and `unlocked` events.
  `QUOTATION_EDIT_LOCK` is now only the default of new quotations.

| Command (final code) | Result |
|---|---|
| ruff, format, mypy, `uv lock --check`, OpenAPI, client, lint, typecheck, Vitest | passed; Vitest 7 |
| host `pytest -m "not s3 and not live"` | 422 passed, 32 skipped (no Pango on Windows), 4 deselected |
| the same in the API image with `REQUIRE_PDF=1` | 454 passed, 4 deselected, none skipped |
| Compose stack, `pytest -m "s3 or live"`, a PDF rendered in the `api` container | 4 passed; `%PDF-1.7` |

Not reviewed by the verifier. The first run had two failures (the mock walk did not call the new route; a migration
test hit L-008), fixed before the figures above.

## 2026-12-10 — A4 Quotations (branch `p4/quotations`, cut from `main` after A3, #11)

FR IDs: FR-03, FR-20 to FR-26, FR-31, FR-32, FR-40 to FR-42, FR-50 to FR-53, FR-60, FR-61, FR-80, FR-82, FR-112,
FR-113, NFR-03 to NFR-05, NFR-07, NFR-08 (server side). Decisions: D10 default, D35, D36, D37, D56 (marks only), D58.

### Change
- `backend/app/domain/quotation.py` (money, weights, totals, numbers, phones, statuses), migration 0004
  (customers, counters, quotations, quotation_items; events gain their foreign key), real customer and quotation
  routes, quotation PDF (`backend/app/pdf`, WeasyPrint, bundled Carlito and Tinos).
- **Edit lock (D58, default on):** confirmed and approved quotations refuse edits. `QUOTATION_EDIT_LOCK=false`
  gives FR-51 and FR-52.
- **PDF (owner, 2026-12-10, D59):** two layouts matching the owner's one-page and two-page references, chosen by
  fit: one page up to 7 ordinary lines; else 12 rows on page 1 and up to 16 on each later page, header and customer
  block on every page, totals on the last. Differences left: no tagline (name centred, D43) and "Page x of y".
- The CI backend job installs Pango and sets `REQUIRE_PDF=1`; the docker job renders a PDF in the API image.

### Commands and results (final code)
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts`, `uv lock --check` | passed; 89 files formatted; mypy 52 files |
| `uv run python scripts/export_openapi.py --check`; `npm run check:api`, `lint`, `typecheck` | up to date; exit 0 |
| `npm test` | Vitest 7 passed |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` (Windows, db on 55432) | 428 passed, 39 skipped (PDF rendering: no Pango on Windows), 4 deselected |
| the same inside the API image with `REQUIRE_PDF=1` | 467 passed, 4 deselected, none skipped |
| Compose stack up, `uv run pytest ../tests/integration -m "s3 or live"`, render a PDF in the `api` container | 4 passed; `%PDF-1.7` |

Review: independent `verifier` (fresh context) **rejected** the first version: numbers and units broken on the PDF,
long names cut off, `size_label` lost after a product delete, a concurrency test that could not fail, row heights
ignoring the size column, empty `QUOTATION_EDIT_LOCK` stopping startup, free-text sheets without sizes. Fixed
(cases A4-59 to A4-64) and the commands above run after the fixes. The fixes were **not** reviewed again.

### Cases
A4: 73 Pass, 0 Fail. The lock toggle (D58) and the D59 PDF changes were **not** reviewed by an independent verifier.

### For the developer and owner (open)
- **Is the edit lock right?** With it on, a wrong item on a confirmed quotation needs an unlock first.
- Confirm takes no `version`: a second device can save between the screen the customer saw and Done.
- Editing an old draft writes its customer name and town over newer ones in the customer record.
- The PDF prints no discount or round-off row (D59): with either one, TOTAL differs from Sub Total with nothing
  on the page to explain it.
- Company contacts on the PDF are now the real ones of the references (D59); settings in A6.
- A rate of 0 counts as "not priced" and blocks confirm.
- Approve is not refused after 15 days; the purge job (A6) removes unapproved ones.
- Files outside the backend lane list: `.github/workflows/ci.yml`, `.env.example`,
  `frontend/shared/src/api/schema.d.ts` (generated).
- Sample quotations are not in `scripts/seed.py` yet.

## 2026-12-10 — A3 follow-up: edit catalog, product images removed, dummy catalog (branch `p3/catalog`)

Owner request of 2026-12-09. FR IDs: FR-10, FR-11, FR-13, FR-14 (server side), NFR-11. Decisions: **D56** (every
signed-in user edits the catalog; create and delete stay `catalog.edit`), **D57** (no product images). The entry of
2026-12-09 below describes the earlier build; its image parts, counts and "writes need `catalog.edit`" no longer hold.

### Change
- Product images removed: both routes, `app/images.py`, the catalog S3 helpers, the image table, `categories.image_path`,
  `S3_PUBLIC_BASE_URL`, Pillow and python-multipart. The S3 containers and the P0 round-trip test stay.
- `PATCH /categories/{id}`, `/products/{id}` and `/products/{id}/variants/{variant_id}` (new): a real change sets
  `edited`, `edited_at`, `edited_by` (migration 0003, edited in place because it is not merged). The mock applies the same rules.
- **Dummy data:** `backend/scripts/data/sample_catalog.json` is now a **DUMMY** steel-shop list (14 categories, 85 products,
  1025 sizes), written by `backend/scripts/build_dummy_catalog.py`. Not the shop's items, weights or prices.

### Commands and results
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts`, `uv lock --check` | passed; 81 files formatted; mypy 47 files |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` (db on 55432) | 284 passed, 4 deselected |
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait`, then `uv run pytest ../tests/integration -m "s3 or live"` | 4 passed |
| `npm run lint`, `typecheck`, `check:api`, `npm test` | exit 0; Vitest 7 passed |

Review: independent `verifier` (fresh context) rejected the first commit: line too long (CI would fail), cases not yet
run, downgrade of a database migrated with the old 0003, mock edits unlike the real routes, weak assertions, stale
documents, dummy PVD prices and reducers. All fixed, and the commands above were run after the fixes.

### Cases
A3: 39 Pass, 6 Removed (A3-03, 16, 17, 18, 26, 30: images), 0 Fail.

### For the developer and owner
- **A database migrated before this change** (old 0003) does not get the new columns from `upgrade head`. Run
  `uv run alembic downgrade 0002_users_sessions_events && uv run alembic upgrade head && uv run python scripts/seed.py`
  on it (this deletes its catalog rows).
- Sales and accountant can now change rates, publish and deactivate products. Only the last editor and time are kept, not earlier values.
- Sizes still cannot be added or removed after a product is created.
- B3-01, B3-02, B3-04 and C3-01 no longer mention images or a gallery.

## 2026-12-09 — A3 Catalog API and image storage (branch `p3/catalog`)

Owner: agent build. FR IDs: FR-10, FR-11, FR-13, FR-14 (server side), NFR-11. Decisions applied: D55 (sizes as
decimal strings, built as `numeric(7,2)`), D38 (sample catalog), D08 and FR-42 (no images in quotations or bills).
Cut from `main` after A2 (#10). No pull request.

### Change
- Migration `0003_catalog`: enums `selling_unit`, `pricing_basis`, `length_option`; tables `categories`, `products`,
  `product_variants`, `product_images` (unique slugs, range checks, RESTRICT and CASCADE foreign keys); working downgrade.
  Models in `backend/app/models/catalog.py`; rules in `backend/app/domain/catalog.py` (unit and pricing fit, label uniqueness).
- Real routes `catalog_api.py` and `public_catalog.py` with the contract of the mock: any staff reads, `catalog.edit` writes;
  search over name, grade, finish, variant label and sizes (LIKE escaped); decimal-string sizes; integer paise; public
  catalog never carries a rate, price, grams or specs and lists published, active products of published categories only.
- Images (`backend/app/images.py`, `storage.py`): JPEG, PNG, WebP and MPO up to 10 MB and 50 megapixels, decoded, rotated upright,
  flattened on white, resized to 1600 px, re-encoded as JPEG without EXIF, stored as `products/<product>/<image>.jpg`; the file is
  written before the row and removed if the commit fails; deletes remove the objects too.
- New error `in_use` (409, delete a category that still has products or sub-categories). `S3_PUBLIC_BASE_URL` is required in staging
  and production. Seed inserts the sample catalog (14 categories, 50 products, 119 variants), local and test only.
- Docs and contract: `docs/API.md`, `docs/DATABASE.md`, `docs/00-decisions.md` (D55), `docs/SECURITY.md` (deployment checks for the
  upload body size and the image bucket), regenerated `docs/openapi.json` and `frontend/shared` client.
- Tests: `tests/integration/test_a3_catalog.py`, `test_a3_images.py` (marker `s3`), `test_a3_schema.py`; `tests/unit/test_a3_rules.py`.
  Updated because A3 changed what they assert: A0-10 (built endpoints with mock off), A1-05 and A2-22 (valid production set has
  `S3_PUBLIC_BASE_URL`), A2-27 (seed env), A2-33 (route that is still unbuilt), the `api` fixture (cleans catalog tables).

### Commands and results
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts` | passed; 81 files formatted; mypy 47 files |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` (db on 55432) | 269 passed, 10 deselected |
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait`, then `uv run pytest ../tests/integration -m "s3"` | stack healthy; 8 passed (upload, resize, EXIF, delete against SeaweedFS) |
| `uv run pytest ../tests/integration -m "live"` (rebuilt stack, mock on) | 2 passed (57 operations over HTTP, served schema equals `docs/openapi.json`) |
| `npm run lint`, `typecheck`, `check:api`, `npm test` | exit 0; Vitest 7 passed |
| api-smoke on the real API (uvicorn, mock off, dev DB, seeded): categories and search as sales, sales create 403, office create 201 (name trimmed), delete a category with products 409 `in_use`, text file as image 400 naming `file`, public catalog 200 with no rate key, unknown slug 404 | all as documented |

Skills used: `run-tests`, `format-lint`, `api-smoke`. Agent: independent `verifier` review (fresh context): approve with two should-fix items,
both fixed (out-of-range numbers gave a 500; phone MPO photos were refused) plus its low items (database-refused values now 400,
failed object deletes logged, deployment notes). Not changed: the framework reads the whole multipart body before the permission
check (needs a proxy limit, recorded as a deployment check); a 50 MP image decodes to about 150 MB while it is processed.

### Cases
31 Pass (A3-01 to A3-31), 0 Fail, 0 Blocked. Not covered here: the staff catalog screens (B3) and the website pages (C3).

### Lessons learned
L-010 (IntegrityError at flush escaped the try: 500 for a duplicate slug), L-011 (MPO photos) and L-012 (MissingGreenlet after a rollback in the category delete race; found by CI, the local run had not reached the race) added to `LEARNED_LESSONS.md`.

### Blockers / next step
- **For the owner / B3:** variants can only be set when a product is created; `PATCH /products/{id}` changes product fields only, and the
  contract has no variant endpoints, so a size or a per-variant rate cannot be edited afterwards. The B3 admin screen needs them: add
  variant endpoints (an API change) before B3, or accept delete and recreate.
- `GET /products` returns unpublished and inactive products too (the screens filter on the flags); say if the picker should hide inactive ones.
- Image URLs point at `S3_PUBLIC_BASE_URL` (default `http://localhost:8333/lakshmi-catalog`): a phone on the Wi-Fi cannot reach the
  loopback-only S3 port (A1); decide for the phone checks (publish the port on the LAN address or serve images through the API).
- Developer: run the branch locally and merge. Next: A4 (`p4/quotations`) or B3.

## 2026-12-09 — A2 Auth, roles and users (branch `backend/a2-auth`)

Owner: agent build. FR IDs: FR-01, FR-02, FR-03 (part), NFR-05 (part), NFR-11. Decisions applied: D17, D54.
Cut from `main` after A1 merged (#9). Branch name: the chain in this file lists `p3/catalog` next, but that is
A3; this slice uses `backend/a2-auth` (the `<phase>/<slice>` rule). No pull request.

### Change
- `backend/app/domain/permissions.py`: the permission catalogue (one source; the mock uses it too) and
  `backend/app/domain/passwords.py`: password policy (12+ characters, no default or common words such as
  `lakshmi` or `password`, not built from the email name, 256 at most).
- Migration `0002_users_sessions_events`: enums `user_role` and `quotation_event_type`; tables `users`, `sessions`,
  `quotation_events`; trigger that refuses UPDATE on `quotation_events`. Downgrade drops all of it.
  Models in `backend/app/models`.
- `backend/app/auth/`: Argon2id hashing (run off the event loop), random session and CSRF tokens stored only as
  HMAC-SHA256 digests (key `SESSION_SECRET`), login with lockout (5 failures, 15 minutes, row locked), 30-day sessions.
- `backend/app/routes/auth.py` and `users.py`: login, logout, `/me`, `/users` (create, role, deactivate, reset password,
  last-owner guard with row locks). Mounted when `MOCK_API` is off; the mock keeps working as in A0. Check order:
  session, CSRF, permission, then validation. Sessions end on role change, deactivation and password reset.
- Contract: new error `owner_protected` (409, `details.reason` `self` or `last_owner`); `max_length` 256 on password
  fields; `docs/API.md`, `docs/SECURITY.md`, regenerated `docs/openapi.json` and `frontend/shared` client.
- Config: `SESSION_SECRET` is required (32+ random characters) in staging and production.
- Scripts: `scripts/create_owner.py` (first owner, any environment, strict), `scripts/seed.py` creates one sample user
  per role (local and test only; refuses staging and production). `.env.example`: `SEED_OWNER_EMAIL`, `SEED_OWNER_PASSWORD`.
- Tests: `tests/integration/test_a2_auth.py`, `test_a2_schema.py`, `support.py`; `tests/unit/test_a2_rules.py`. Three
  earlier tests changed because A2 changed what they assert: A0-10 (mock off now serves health and the A2 endpoints),
  A1-02 (the snapshot ignores PostgreSQL's OID-based NOT NULL names), A1-05 (the valid production set has a `SESSION_SECRET`).

### Commands and results
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts` | passed; 71 files formatted; mypy 42 files |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` (db on 55432) | 193 passed, 4 deselected |
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait`, then `uv run pytest ../tests/integration -m "s3 or live"` | healthy; 4 passed |
| api-smoke against the real API (`uvicorn`, mock off, dev DB, seeded users): `/me` without cookie, bad login, login, `/me`, POST `/users` without CSRF, weak password, list, owner deactivates self, unbuilt route, logout | 401, 401, 200 with HttpOnly SameSite=lax cookie, 200, 403 `csrf_failed`, 400 naming `temporary_password`, 200 (4 users, no secrets), 409 `owner_protected`, 404, 204 then 401 |
| `npm run lint`, `typecheck`, `check:api`, `npm test` | exit 0; Vitest 7 passed |

Skills used: `run-tests`, `format-lint`, `api-smoke`. Agents: independent `verifier` review (fresh context): approve, no
blockers. Its findings fixed: Argon2 blocked the event loop and passwords had no length limit (now threadpool and
256 max), an owner demoted while waiting kept going (now refused 403), duplicate-email message (now checks the
constraint), `last_seen_at` refresh untested (test added). Accepted and documented in `docs/SECURITY.md`: only an
existing email can answer 423. Not done: expired session rows are not purged (A6 job).

### Cases
28 Pass (A2-01 to A2-28), 0 Fail, 0 Blocked. Not covered here: staff-app cases B2-*.

### Lessons learned
L-008 added (asyncpg `cache lookup failed for type` after a test migrates down and up: dispose the test engine).

### Blockers / next step
- Branch name: `backend/a2-auth` (the chain now lists it; A3 is `p3/catalog`). Developer: run the branch locally and merge.
- Next: A3 (catalog) on `p3/catalog`, or B1 and B2 (staff app shell, login, change-password screen) on a staff-app branch.

### Addendum: change password and the forced change (same branch, after the first A2 push)
- `POST /auth/change-password` (current and new password, same policy as create and reset, 204, ends the user's other
  sessions, clears `must_change_password`; a wrong current password counts towards the lockout, 423 when locked).
- While `must_change_password` is set every route except change-password, logout and `/me` answers 403
  `password_change_required` (after the session and CSRF checks, before the permission). `must_change_password` is in
  `/me` and the login response. Documented in `docs/API.md` and `docs/SECURITY.md`; `docs/openapi.json` and the client regenerated.
- First owner made by `scripts/create_owner.py` must change the password (typed on a command line); local sample users do not.
- Review (verifier, fresh context) rejected the first version: the row re-read under `FOR UPDATE` returned the copy the
  guard had loaded, so parallel wrong guesses could skip the lockout. Fixed with `populate_existing` on every lock-then-decide
  select (`service.py`, `auth.py`, `users.py`); tests added that fail without it (L-009). Other findings LOW: no action.
- Cases A2-29 to A2-36: 8 Pass. All 36 A2 cases Pass.
- Commands: `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` 203 passed, 4 deselected;
  `-m "s3 or live"` 4 passed on the rebuilt Docker stack; ruff, format check, mypy, `export_openapi.py --check`,
  `npm run lint`, `typecheck`, `check:api`, `npm test` (7 passed) all pass. api-smoke on the real API: login shows the flag,
  `/users` 403 `password_change_required`, wrong current 400, weak new 400, change 204, `/users` 200, old password 401, new 200.
- Lessons: L-009 (LEARNED_LESSONS.md); `LEARNED_LESSONS.md` created (LL-001 VERIFIED; LL-002 and LL-003 OPEN, meaning unconfirmed).
- Deployment check recorded (also in `docs/SECURITY.md`): the sign-in email hint (only an existing account answers 423) is accepted for
  now; before go-live the owner confirms it and a per-IP rate limit is set at the proxy for `/api/auth/login` and `/api/auth/change-password`.

### Addendum: fixes from the PR 10 review comment
- `docs/DATABASE.md` users line now lists `must_change_password`, `created_at` and `updated_at` (matches migration 0002 and the model).
  Note: case A2-23 compares the models with the migration, not with `DATABASE.md`; the doc was corrected by hand.
- `full_name` in `UserCreate` and `UserPatch` is stripped before the length check (`PersonName` in `backend/app/schemas/misc.py`), so a blank
  name is 400 `validation_failed` naming `full_name` instead of being saved as an empty string. New case A2-37 written first, then the test
  (it failed 3 of 4 blank values before the fix). `docs/openapi.json` is unchanged (the schema still says minLength 1).
- Results (2026-12-09): `uv run ruff check . ../tests`, `ruff format --check`, `uv run mypy app scripts` pass; `export_openapi.py --check` up to date;
  `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` 208 passed, 4 deselected. All 37 A2 cases Pass.

## 2026-12-09 — A1 Backend skeleton (branch `p2/auth-shell`)

Owner: agent build. FR IDs: NFR-05 (part). Decisions applied: D54. Cut from `main` (A0 merged as #8).
Scope note: the prompt called A1 the "auth shell"; `plans/phases/PHASE_A_BACKEND.md` defines A1 as the
backend skeleton and puts login, CSRF, roles and users in A2 and the frontend shell in B1/B2. The plan
was followed; A2, B1 and B2 are not started. Pull request #9 opened by the developer on request.

### Change
- `backend/app/config.py`: `Settings.validate_runtime()` run by `get_settings()`; staging and production refuse
  `MOCK_API=true`, `COOKIE_SECURE=false`, empty S3 keys and the local default database password; every
  environment requires `postgresql+asyncpg://`. Errors name settings, never values (also for malformed values).
- `backend/app/db.py`: constraint naming convention. `backend/alembic/env.py`: URL from `DATABASE_URL`, `%` escaped, `compare_type`.
  `backend/alembic/versions/0001_baseline.py`: empty baseline (forward and rollback: nothing).
- `infra/docker-compose.yml`: `db` and `s3` ports bound to `127.0.0.1`. `.github/workflows/ci.yml`: migrate up, down, up.
- Tests: `tests/integration/test_a1_skeleton.py`, `tests/unit/test_a1_config.py`. Cases A1-01 to A1-06.

### Commands and results
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts` | all passed; mypy 31 files |
| `uv run alembic upgrade head && downgrade base && upgrade head` (dev DB, port 55432) | exit 0 each |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` | 121 passed, 4 deselected |
| `uv run pytest ../tests/integration -m "s3 or live"` (rebuilt stack) | 4 passed |
| `npm run lint`, `typecheck`, `check:api`, `npm test` | exit 0; Vitest 7 passed |
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait`, `curl localhost:8000/api/health` | healthy; 200 `{"ok":true,...}`; db and s3 ports on 127.0.0.1 |

Skills used: `run-tests`, `format-lint`, `api-smoke` (health only: no endpoint changed, mock contract unchanged).
Agents: independent `verifier` review: approve, no blockers. Its medium finding (pydantic could print a secret
value for a malformed typed field) is fixed with a test; its other notes: weak-password and `SESSION_SECRET`
checks belong to A2, and the A1-02 snapshot is nearly empty until A2 adds tables.

### Cases
6 Pass (A1-01 to A1-06), 0 Fail, 0 Blocked. Deferred to deployment phase: the staging firewall part of A1-03.

### Lessons learned
none (no new error needed a fix entry)

### Blockers / next step
- Developer: confirm A1 only was intended; then A2 (auth, users) on this branch.
- Storage ports are loopback-only: a phone cannot reach S3 directly; revisit in A3.

## 2026-12-09 — A0 Contract and mock API (branch `p1/mock-api`)

Owner: devvvv (agent build). FR IDs: none; new NFR-11 (API contract complete, checked, typed).
Decisions: D55 new (precision of millimetre sizes), D54 (local only). Cut from `main` after P0
merged (#6). No pull request.

### Change
- `backend/app/schemas/`: Pydantic request and response models for every endpoint of `docs/API.md`.
  Money is whole paise (max 10^12), weight whole grams (max 10^9), quantities and millimetre sizes are
  decimal strings, no GST anywhere. `backend/app/errors.py`: one error shape `{error:{code,message,details}}`;
  validation is 400 `validation_failed`, no route or method is 404 `not_found`.
- `backend/app/routes/` and `backend/app/mock/`: 57 operations served from fixed placeholder data built
  from the P0 sample catalog (plus one unpublished sample product for the public 404). Mock sessions use
  the real cookie (`lakshmi_session`, HTTP-only, SameSite=Lax, Secure when `COOKIE_SECURE=true`) and
  CSRF rules (`X-CSRF-Token`), the permission table of `docs/SECURITY.md`, and `X-Mock-Error: <code>` forces any documented error.
  Every mock response carries `X-Data-Source: mock-sample`. `MOCK_API=true` is the Compose default; without it only `/api/health` exists.
- `docs/openapi.json` generated by `scripts/export_openapi.py` (`--check` fails when stale); no 422 and no
  `HTTPValidationError`; each route carries `x-permission`.
- `frontend/shared/src/api/`: typed client (`openapi-fetch`) generated from `docs/openapi.json` with
  `npm run generate:api`; `npm run check:api` fails when stale; CSRF header added after login; `ApiError`.
- `tests/fixtures/`: synthetic factory, `mock_walk.py` (one request per operation, used in process and over
  HTTP) and golden rule cases (`rules/*.json`) from `plans/ACCEPTANCE_CASES.md`.
- CI: backend job runs `-m "not s3 and not live"`; docker job runs the S3 and live walks; frontend job runs `check:api`.
- Docs: `docs/API.md` (mock mode, error details, auth names, schemas), `docs/PRD.md` and `traceability.csv`
  (NFR-11), `docs/00-decisions.md` (D55), `CLAUDE.md` commands, `.env.example` names.

### Commands and results
| Command | Result |
|---|---|
| `uv run ruff check . ../tests`, `ruff format --check . ../tests`, `uv run mypy app scripts` | all passed; 54 files formatted; mypy no issues in 31 files |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"` | 98 passed, 4 deselected |
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait` (fresh volumes), `curl localhost:8000/api/health` | db, s3, api healthy; 200 `{"ok":true,"time":...}` |
| `uv run pytest ../tests/integration -m "s3 or live" -v` (stack up, `MOCK_API=true`) | 4 passed: all 57 operations called over HTTP, each status and body valid against `docs/openapi.json`; the served schema equals `docs/openapi.json`; S3 round trip |
| `npm ci && npm run lint && npm run typecheck && npm run check:api && npm test` | all exit 0; Vitest 7 passed (client and generated-types tests) |
| `npm run generate:api`, edit `schema.d.ts` by one word, `npm run check:api` | fresh: exit 0; after the edit: exit 1; restored: exit 0 |
| `npm run build`, `npm run test:e2e` | staff and web built; Playwright 2 passed |

Skills used: `run-tests`, `format-lint`, `api-smoke` (every stub endpoint called against the Docker stack).

### Cases
A0-01 to A0-12, A0-14 and A0-15 Pass (evidence: the tests above; the case rows hold the file names).
A0-13 Pass: CI run 48256284275 on the pushed branch, backend, frontend and docker jobs success.
Within the cases: A0-02 also proved that `export_openapi.py --check` exits 1 on an edited file.

### Independent review (verifier agent, separate context)
- Review 1 rejected the branch: one lint failure that would fail CI, and contract gaps (login did not
  declare 401; a default 422 schema contradicted the 400 error shape; bill list lacked quotation number
  and phone; snapshot lost the address; discard rule had no 403; cookie had no Secure option; no failed
  spam-check error; no upper bounds; no per-unit quantity rules; 405 answered as not_found by accident;
  D-number missing for mm precision). All were fixed in commits 673145f and 810aa2b with new cases
  A0-14 and A0-15 and tests.
- Review 2 (after the fixes): approved. Notes: re-run A0-11 (Docker live walk) locally before merge; set `COOKIE_SECURE=true` in the deployment phase.

### Not done / flagged
- Lane: the typed client lives in `frontend/shared`, which is a Phase B lane, but `plans/phases/PHASE_A_BACKEND.md`
  step A0 and `plans/IMPLEMENTATION.md` step 2 put it in A0, and the task asked for it. Developer to confirm.
- Millimetre sizes: `docs/DATABASE.md` says integers; the sample catalog has 1.2 mm and 19.05 mm. The contract
  sends decimal strings; A3 decides the column type (D55).
- `MOCK_API` keeps no state: a save returns the sample record with the version rules applied; the totals
  in a save response are the fixed sample totals, not recomputed (the real rules arrive in A4).
- npm reports 4 moderate advisories in a build-time dependency of the PWA plugin (unchanged from P0).

### Next step
- Developer: run the branch locally (Docker stack, `npm run dev -w staff`) and merge.
- Next milestone: A1 on branch `p2/auth-shell`, cut from `p1/mock-api`.

## 2026-12-08 — Claude Code setup: agents, skills and git guard hook (branch `p0/claude-setup`)

Owner: devvvv. Tooling only, no product code; cut from `p0/setup` (side branch, not part of the
phase chain). FR IDs: none.

### Change
- `.claude/agents/`: `triager`, `test-writer`, `fixer`, `verifier`, rewritten for this repo
  (uv and pytest, npm with Vitest and Playwright, Compose in `infra/`, SeaweedFS S3, whole paise
  and grams, no GST, lanes, case IDs first). The verifier reviews any money, quotation or bill code
  independently and cannot edit files.
- `.claude/skills/`: `run-tests`, `format-lint`, `api-smoke` with this repo's real commands.
- Not copied from the source project: its bundled program and the hooks that ran it, its state
  folder, its own git-workflow rules, and its issue and progress records.
- Rule added to `.claude/rules/git-workflow.md` and `CLAUDE.md`: push only to the phase branch
  (chain above), never to `main`, never force-push; a pull request only after the owner explicitly
  asks in that conversation; if the owner has not answered, wait and do nothing.
- `.claude/settings.json` + `.claude/hooks/guard-git.cjs` (Node only, no packages): a PreToolUse
  hook on Bash and PowerShell that exits 2 for `git push` to `main` or `master`, force pushes,
  `--all`, `--mirror`, remote branch deletes, `gh pr create` and `gh api .../pulls` writes. When the
  owner asks for a pull request they run it themselves with the `!` prefix. Limits are listed at
  the top of the script (git aliases, `cd` into another repository before a bare push).

### Commands and results
| Command | Result |
|---|---|
| `node .claude/hooks/guard-git.test.cjs` | 44 of 44 passed: 26 blocked as expected, 18 allowed; 4 of the allowed pushes were also executed for real against a throwaway local remote and succeeded |
| blocked (each exit code 2) | `git push origin main`, `master`, `HEAD:main`, `refs/heads/main`, `--force`, `-f`, `-uf`, `--force-with-lease`, `+branch`, `:branch`, `--delete`, `--all`, `--mirror`, bare `git push` and `git push origin` while on `main`, `git -C <dir> push origin main`, chained and `bash -c` forms, `gh pr create`, `gh -R x pr create`, `gh api .../pulls` with `-X POST` or `-f` |
| allowed (exit 0) | `git push -u origin <phase branch>`, `git push origin <phase branch>`, bare `git push` on a phase branch, `git push origin HEAD`, `p0/mainframe`, `--tags`, `git pull origin main`, `git fetch`, `git status`, `gh pr view`, `gh pr list`, `gh run list`, `gh api .../pulls` read |
| hook command exactly as in `settings.json`, fed JSON on stdin from a shell | force push gave exit 2 with the message; `git push -u origin p0/claude-setup` gave exit 0; invalid input gave exit 0 (never blocks on a parse error) |
| grep of the new agents and skills for receipt, Electron, decimal money, the source project's tool and AI wording | no matches |

### Not tested
- The hook was exercised as a script with the same input Claude Code sends, not inside a live
  Claude Code session: settings are read when a session starts, so start a new session to have it
  active. Check once with `git push --force` on a throwaway branch name; it should be refused.

### Next step
- Developer: review the branch (`p0/claude-setup`), merge when happy. Next milestone is still A0 on
  `p1/mock-api` from `p0/setup`.

## 2026-12-08 — P0 independent check, local-only development (branch `p0/setup`)

Owner: devvvv. Checked independently from a fresh checkout of `p0/setup` at 308f259.
Decisions: D53 and ADR 0008 accepted (SeaweedFS); D54 new: development and testing are local
only, hosting is deferred to a deployment phase, and host names (Vercel, Render, Supabase) are
examples. D22, D23, D28 and D33 moved to "Deferred to deployment phase" in `docs/00-decisions.md`;
ADR 0006 status "Deferred to deployment phase".

### Commands and results (fresh run, Linux, Docker 29)
| Command | Result |
|---|---|
| `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --wait` (empty volumes) | db, s3, api healthy in 32 s; `s3-init` exited 0, `buckets ready: lakshmi-catalog lakshmi-private` |
| `curl localhost:8000/api/health` | 200 `{"ok":true}` |
| `uv sync --locked`; `uv run ruff check . ../tests`; `uv run ruff format --check . ../tests`; `uv run mypy app scripts` | all passed; mypy no issues in 10 files |
| `uv run alembic upgrade head && uv run python scripts/seed.py` | OK; database connected |
| `uv run pytest ../tests/unit ../tests/integration` (DB on 55432, S3 keys `local`) | 14 passed |
| `uv run pytest ../tests/integration -m s3 -v` | 2 passed (buckets exist; upload, download, delete round trip on SeaweedFS) |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `npm ci && npm run lint && npm run typecheck && npm test` | all exit 0; Vitest 3 passed; `npm ci` still reports the 4 moderate `minimatch` advisories noted below |
| `npm run build` | staff: `manifest.webmanifest` ("Lakshmi Staff", standalone, 192/512/maskable icons), `sw.js`, `workbox-*.js`, `<link rel="manifest">`; web: no manifest, no service worker |
| `npm run test:e2e` | 2 passed (staff on Pixel 7, web on desktop Chrome) |
| `git grep` for key, secret, token and password values, AWS/GitHub/OpenAI key shapes, `.env` files | none; `.env.example` names only |
| `git grep -i minio` | only history notes, ADR 0008, D02/D53 and one Compose comment explaining the switch |
| commit authors and messages on the branch | plain messages, no attribution trailers |

Notes from this run (machine-specific, no repo change needed): the cloud machine re-signs HTTPS,
so the API image was built with its CA added in a throw-away copy of `Dockerfile.api`; its
preinstalled Chromium was older than Playwright 1.65, so e2e ran with `PLAYWRIGHT_CHROMIUM_PATH`
(already supported by `frontend/playwright.config.ts`). On a normal machine `--build` and
`npx playwright install chromium` work as written.

Found, not changed: three of the PDF templates in `docs/pdf/` carry the drawing tool's name in
their embedded metadata (they came from the developer). Re-export them without metadata if that
matters.

### Change
- D53, ADR 0008: Accepted. D54 added. D22, D23, D28, D33: deferred section. ADR 0006: deferred,
  hosts are examples, two front ends become two Vercel projects in the client's account later.
- `plans/DEPLOYMENT.md`: new "Development phase (now): local only" section; staging, production,
  previews, release and backups labelled deployment phase (kept, not deleted).
- Rules, `CLAUDE.md`, `plans/IMPLEMENTATION.md`, `plans/TESTING.md`, runbook, watcher, UAT
  checklist, PR template: the developer check is a local run (desktop and phones over Wi-Fi);
  HTTPS-only phone checks wait for the deployment phase.
- Cases: P0-09 and P0-12 "Deferred to deployment phase" (new result value in `tests/README.md`);
  A4-35 timed locally; `traceability.csv` NFR-05 updated.

### Cases
13 Pass (P0-01 to P0-08, P0-10, P0-11, P0-13, P0-14, P0-15), 0 Fail, 2 Deferred to deployment
phase (P0-09, P0-12). Nothing blocked.

### Next step
- Developer: run `p0/setup` locally (and the staff app on a phone over Wi-Fi), then merge.
- Next milestone after merge: A0 (mock API), branch `p1/mock-api` from `p0/setup`.

## 2026-12-08 — P0 Foundations (branch `p0/setup`)

Owner: devvvv (agent build). FR IDs: none (foundations); NFR-05 partly (P0-10). Decisions applied:
D38 (sample catalog until the item list arrives), D33 (no backend host picked; local Docker
Compose only), D53 new (MinIO replaced by SeaweedFS, ADR 0008 proposed).
Started from the earlier `chore/p0-foundations` work (cherry-picked onto `p0/setup`, which is cut
from `main`); that branch is left untouched.

### Change
- `infra/`: Docker Compose with PostgreSQL 16 (creates `lakshmi_test`), SeaweedFS S3 server plus
  `s3-init` for the two buckets, API container; worker behind `--profile worker` until A6 applies
  the Procrastinate schema. `Dockerfile.api` (Python 3.12 slim, uv).
- `backend/`: FastAPI app with `GET /api/health`, settings, async SQLAlchemy engine, S3 client,
  Procrastinate app, Alembic (async, no revisions yet), `scripts/seed.py` (checks the database and
  validates the catalog file), `scripts/export_openapi.py` (+ `--check`), ruff, mypy strict, uv lock.
- `backend/scripts/data/sample_catalog.json`: **SAMPLE placeholder catalog** (D38), 14 categories,
  50 products, 119 sizes, from what Indian SS traders commonly stock; every product flagged
  `specs.sample = true`; replacement steps in its README and `docs/PRODUCT_CATALOG.md`.
- `frontend/`: npm workspaces `staff`, `web`, `shared` (React 19, Vite 8, TypeScript 6), ESLint,
  Vitest, Playwright config; `vercel.json` per app with the SPA fallback (no `/api` rewrite until D33).
- `tests/`: `pytest.ini`, unit (sample + catalog rules), integration smoke, e2e smoke per front end.
- `.github/workflows/ci.yml`: backend (ruff, mypy, alembic, seed, pytest, openapi check), frontend
  (lint, typecheck, Vitest, build, Playwright), docker (Compose up, health, buckets).
- Docs: ADR 0008, D53, MinIO → SeaweedFS in the docs, CLAUDE.md commands, `.env.example` (names only).

### Commands and results
| Command | Result |
|---|---|
| `docker compose -f infra/docker-compose.yml down -v`, then `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait` | db, s3, api healthy; `s3-init` exited 0 and logged `buckets ready: lakshmi-catalog lakshmi-private` |
| `curl localhost:8000/api/health` | 200 `{"ok":true}` |
| `uv sync --locked` | OK (Python 3.12.16) |
| `uv run ruff check . ../tests && uv run ruff format --check . ../tests && uv run mypy app scripts` | all passed; mypy no issues in 10 files |
| `uv run alembic upgrade head && uv run python scripts/seed.py` | OK; "Catalog OK: 14 categories, 50 products, 119 variants" |
| `S3_ACCESS_KEY_ID=local S3_SECRET_ACCESS_KEY=local uv run pytest ../tests/unit ../tests/integration` (DB on `localhost:55432`) | 14 passed (12 earlier + 2 S3: buckets exist, upload/download/delete round trip) |
| `uv run pytest ../tests/integration -m s3 -v` | 2 passed |
| first run on host port 5432 | 1 failed: `password authentication failed for user "lakshmi"`, a Windows Postgres service owns 5432 (see Blockers); re-run on 55432 passed |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `npm ci && npm run lint && npm run typecheck && npm test` | all exit 0; Vitest 3 passed |
| `npm run build -w staff` | built; `dist/manifest.webmanifest` (name "Lakshmi Staff", standalone, 192, 512 and maskable icons), `sw.js` and `workbox-*.js` present, `<link rel="manifest">` in `index.html` |
| `npm run build -w web` | built; no manifest and no service worker |
| `npm run build` | staff and web built |
| `npx playwright install chromium`, `npm run test:e2e` | 2 passed |

### Cases
13 Pass (P0-01 to P0-08, P0-10, P0-11, P0-13, P0-14, P0-15), 0 Fail,
1 Blocked (P0-12, D33), 1 Not run (P0-09 Vercel previews, developer); both later deferred to the
deployment phase (D54). P0-08: CI run 48067000760 on
`p0/setup` (commit 058c6af), all three jobs success. Earlier runs on this branch failed (invalid YAML, S3 tests in the backend job, `up --wait` with a slow `s3-init`) and were fixed.

### Lessons learned
L-002 (MinIO image gone), L-003 (pytest config location), L-004 (Playwright module resolution),
L-005 (tsc TS6310), L-006 (scripts import path), L-007 (SeaweedFS readiness and `list_buckets`) added.

### Changes made in this branch on top of the cherry-picked work
- `s3` healthcheck needs master, filer and S3 port; `s3-init` retries until both buckets are listed
  and exits 1 otherwise (it ran too early and hid errors before, which failed CI).
- New S3 round trip test `tests/integration/test_s3_roundtrip.py` and a CI step for it; cases P0-14, P0-15.
- `vite-plugin-pwa` in `frontend/staff` (manifest, service worker, placeholder icons).
- ADR renamed to `docs/adr/0008-seaweedfs-local-storage.md`; MinIO removed from ADR 0005 and D02.
- Compose: `DB_HOST_PORT` (default 5432) so the database can use another host port.

### Blockers / next step
- Superseded by the independent check above: D53 accepted; Vercel projects (P0-09) and D33
  (P0-12) deferred to the deployment phase (D54). Still open: item list (D38) to replace the
  sample catalog.
- Not recorded here (outside P0's lane): the 2026-12-08 answer that edited quotations show
  "(Edited)" instead of "Rev N" (D41) needs a docs branch.
- `npm install` of `vite-plugin-pwa` reports 4 moderate advisories in `minimatch` (a build-time
  dependency of `workbox-build`, never shipped to browsers). The suggested fix downgrades the
  plugin; left as is, to be reviewed by the developer.
- Windows machines with a local Postgres service on 5432 should run Compose with `DB_HOST_PORT=55432`
  and point `DATABASE_URL` / `TEST_DATABASE_URL` at that port.
- Next milestone after merge: A0 (mock API), branch `p1/mock-api` from `p0/setup`.

## 2026-12-07 — Quotation PDF template and branch-only workflow (branch `docs/quotation-pdf`)

Owner: devvvv. Reviewer: devvvv. FR IDs: none implemented (planning only).

### Change
- Saved the developer's quotation templates (one page, two pages; dummy items) in
  `docs/pdf/quotation/` and wrote the exact layout, colours, fonts, field sources and page
  flow in its README. D30 closed.
- ADR 0007: PDFs rendered on the server from HTML/CSS with WeasyPrint, bundled Carlito/Tinos fonts.
  D34 closed. Page count follows the lines automatically (no separate one-page/two-page choice).
- PDF endpoints and `pdf_not_available` in `docs/API.md`; quotation PDF added to A4, bill PDF to A5
  (a loading slip was planned here and later removed, D48); cases A4-26–A4-35, A5-13–A5-14, B4-22; B4-11 and B7-06 unblocked.
- Quotation number default now follows the template, `LE/QTN/2026/001` (D36 replaces D14).
- Template answers: any `LE` number (template form kept, D36); pipes and rods kg only (D37);
  items and units wait for the item list (D38); one-page style with `SS` names (D39); footer
  icons kept (D40); "Page 1 of 2" in the bottom band (D42).
- Workflow: agents never open pull requests. They push a feature branch and send the handoff in
  `tests/AGENT_RUNBOOK.md` §9; the developer reviews and merges. Rules, plans and tests updated.

- Invoice templates (one page, two pages) saved in `docs/pdf/bill/` with their layout spec; D31
  closed. Bill numbers follow the template, `LE/INV/2026/001` (D13 updated). Header shows only
  "Lakshmi Enterprises" on quotations and bills (D43). Answers: contact row on every page,
  Thank You! on the last (D45); quotation number under Invoice Date (D46). New requirement:
  direct bill for walk-in customers (D47, FR-76–FR-79).
- Flow change: no delivery to-do, no `delivered` status, no loading slip (D48). Approved
  quotations go to billing: Make bill copies the lines into an editable bill draft (add, remove,
  change items, weights, rates; quotation unchanged, D49), then confirmation and issue; quotation
  becomes `billed`. New `bill_items`, `bill_events`; bill drafts purged after 15 days. Bill and
  B5 cases rewritten; FR-62–64 removed.
- Owner reports (D50, FR-95–FR-99): weekly/monthly summary, item quantities and bill list as
  landscape PDF or Excel; owner and accountants (D51); milestones A9 and B8 (roadmap step 8b).
- Review fixes: yearly number reset cases A4-36–A4-38 and A5-27 (IST year, 31 Dec / 1 Jan
  boundary, 4-digit growth); quotation note reworded without "delivery" (D52, case A4-39). Cases A5-15–A5-20; B5-12 unblocked.

### Commands and results
| Command | Result |
|---|---|
| `pdfinfo`, `pdffonts`, `pdfimages -list`, `pdftotext -layout` on both templates | A4; Carlito + Tinos; 0 raster images; text extracted for the spec |
| Sum of template amounts | quotations 63,765.00 and 1,18,695.00; invoices 63,765.00 and 1,31,275.00; all match |

### Blockers / next step
- Developer: item list (D38), D41 (Rev N), D33 (backend host), D16 (roles).
- Next: P0 on branch `chore/p0-foundations`.

## 2026-12-07 — Record the owner's answers (branch `docs/owner-answers`)

Owner: devvvv. Reviewer: devvvv. FR IDs: none implemented (planning only).

### Change
- Accepted D11 (rates include all taxes; no GST, tax % or GSTIN on quotations), D12 (bill is an
  internal bill, not a GST invoice), D13 (bill series `LE/B/0001`, never resets), D17 (own login
  per person, with a role), D28 (front ends on Vercel), D29 (design in Stitch + Figma).
- New ADR 0006 (proposed): Vercel for front ends with `/api/*` rewritten to the backend; backend
  (API, worker, PostgreSQL) on one small server in India with Docker Compose. D33 narrowed to
  the backend host and S3 provider.
- D35: two steps. Done → confirmation screen → Done saves it confirmed with a number and the PDF;
  within 15 days staff search by number and tap the tick, which turns green (approved). Sales,
  office and owner can approve.
- GSTIN removed from customers and settings; counters use `period`; new cases P0-12 (Vercel
  rewrite and cookie) and A4-24 (no GST fields).

### Commands and results
| Command | Result |
|---|---|
| (none) | Docs only |

### Blockers / next step
- Developer: D33 (backend host), D16 (roles: loading staff, accountants). PDF templates (D30, D31).
- Next: P0 on branch `chore/p0-foundations`.

## 2026-12-07 — Switch the plan to the team stack (branch `docs/team-stack`)

Owner: devvvv. Reviewer: devvvv. FR IDs: none implemented (planning only). Requirements unchanged.

### Change
- ADR 0005 (supersedes ADR 0002): React + TypeScript + Vite (staff PWA via `vite-plugin-pwa`,
  website pre-rendered at build time), FastAPI (Python 3.12+), PostgreSQL 16 + SQLAlchemy +
  Alembic, S3 (MinIO locally), Procrastinate, Docker Compose, `uv` + npm.
- PDF approach left open (D34) until the owner's templates arrive; no paid PDF API planned.
- Updated architecture, database, API (session cookie + CSRF, PDF and public endpoints),
  security, business rules (golden cases shared by Python and the TypeScript preview), screens,
  exports, design, lessons-learned example, decisions (D02, D22, new D32 website rendering,
  D33 hosting), plans, phases, tests, rules, CLAUDE.md, PR template.

### Commands and results
| Command | Result |
|---|---|
| (none) | Docs only |

### Blockers / next step
- Owner: D10, D16, D17. User: D32 (website rendering), D33 (hosting), PDF templates (D30, D31),
  then plan PDFs (D34).
- Next: P0 on branch `chore/p0-foundations`.

