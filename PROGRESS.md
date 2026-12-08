# Progress

Newest entry first. Record date, milestone, FR IDs, changed files, the exact commands run and
their results, blockers, reviewer and next step (format: `tests/AGENT_RUNBOOK.md` §5).
This file is how the next developer or Claude session knows where things stand.

## Current status

| Step | Milestone | State | Next |
|---|---|---|---|
| 0 | Decisions with owner | D30 (quotation format) and D34 (PDFs) decided; D36, D37, D39, D40, D42 answered; D38 (item list), D41, D10, D16 open; hosting (D22, D23, D28, D33) deferred to the deployment phase (D54); bill format D31 received | Answer D36–D41 |
| 1 | P0 Foundations | Built and independently re-tested on `p0/setup` (2026-12-08): 13 of 15 cases Pass, P0-09 and P0-12 deferred to the deployment phase (D54). D53 / ADR 0008 accepted | Developer: run the branch locally, then merge; next A0 on `p1/mock-api` |

## Branch chain

Each branch is cut from the one before it, so every phase builds on tested work. Agents push the
branch and report it; they open no pull requests. The order follows `plans/IMPLEMENTATION.md`
(it differs from the first chain suggested, which put auth before the mock API and listed
quotation PDFs, reports and the website as separate numbered phases).

| # | Branch | Milestones | From |
|---|---|---|---|
| 1 | `p0/setup` | P0 foundations | `main` |
| 2 | `p1/mock-api` | A0 contract stubs, `docs/openapi.json`, typed client | `p0/setup` |
| 3 | `p2/auth-shell` | A1, A2, B1, B2: auth, roles, users, staff app shell, PWA install | `p1/mock-api` |
| 4 | `p3/catalog` | A3, B3: catalog API, storage, screens | `p2/auth-shell` |
| 5 | `p4/quotations` | A4, B4: quotation rules, numbering, PDF, screens | `p3/catalog` |
| 6 | `p5/bills` | A5, B5: bill drafts, issue, cancel, bill PDF | `p4/quotations` |
| 7 | `p6/dashboard-settings` | A6, B6 (part): purge job, dashboard, settings, go-live pilot | `p5/bills` |
| 8 | `p7/enquiries-offline` | A7, A8, B6, B7: enquiries, push, CSV, sync, offline outbox | `p6/dashboard-settings` |
| 9 | `p8/reports` | A9, B8: owner and accountant reports | `p7/enquiries-offline` |
| 10 | `p9/website` | C1–C6: marketing website | `p8/reports` |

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

