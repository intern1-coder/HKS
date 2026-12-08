# Progress

Newest entry first. Record date, milestone, FR IDs, changed files, the exact commands run and
their results, blockers, reviewer and next step (format: `tests/AGENT_RUNBOOK.md` §5).
This file is how the next developer or Claude session knows where things stand.

## Current status

| Step | Milestone | State | Next |
|---|---|---|---|
| 0 | Decisions with owner | D30 (quotation format) and D34 (PDFs) decided; D36, D37, D39, D40, D42 answered; D38 (item list), D41, D10, D16, D33 open; bill format D31 received | Answer D36–D41 |
| 1 | P0 Foundations | Built on `chore/p0-foundations`: 11 of 13 cases Pass, P0-09 Vercel previews for the developer, P0-12 blocked on D33 | Developer: decide D53, set up Vercel projects, test previews, merge |

## 2026-12-08 — P0 Foundations (branch `chore/p0-foundations`)

Owner: devvvv (agent build). FR IDs: none (foundations); NFR-05 partly (P0-10). Decisions applied:
D38 (sample catalog until the item list arrives), D33 (no backend host picked; local Docker
Compose only), D53 new (MinIO replaced by SeaweedFS, ADR 0008 proposed).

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
| `docker compose -f infra/docker-compose.yml up -d --build --wait` (fresh volumes) | db, s3, api healthy; s3-init created `lakshmi-catalog`, `lakshmi-private` |
| `curl localhost:8000/api/health` | 200 `{"ok":true}` |
| `uv sync --locked` | OK |
| `uv run ruff check . ../tests && uv run ruff format --check . ../tests && uv run mypy app scripts` | all passed; mypy no issues in 10 files |
| `uv run alembic upgrade head && uv run python scripts/seed.py` | OK; "Catalog OK: 14 categories, 50 products, 119 variants" |
| `uv run pytest ../tests/unit ../tests/integration` | 12 passed |
| `uv run python scripts/export_openapi.py --check` | up to date |
| `npm ci && npm run lint && npm run typecheck && npm test` | all exit 0; Vitest 3 passed |
| `npm run build` | staff and web built |
| `npm run test:e2e` | 2 passed |

### Cases
11 Pass, 0 Fail, 1 Blocked (P0-12, D33), 1 Not run (P0-09 Vercel previews, developer). P0-08 is
recorded from the branch's CI run.

### Lessons learned
L-002 (MinIO image gone), L-003 (pytest config location), L-004 (Playwright module resolution),
L-005 (tsc TS6310), L-006 (scripts import path) added.

### Blockers / next step
- Developer: D53 (SeaweedFS recommended), create Vercel projects for `frontend/staff` and
  `frontend/web` (P0-09), D33 for P0-12, item list (D38) to replace the sample catalog.
- Not recorded here (outside P0's lane): the 2026-12-08 answer that edited quotations show
  "(Edited)" instead of "Rev N" (D41) needs a docs branch.
- Next milestone after merge: A0 (mock API).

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

