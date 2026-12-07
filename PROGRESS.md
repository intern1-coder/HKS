# Progress

Newest entry first. Record date, milestone, FR IDs, changed files, the exact commands run and
their results, blockers, reviewer and next step (format: `tests/AGENT_RUNBOOK.md` §5).
This file is how the next developer or Claude session knows where things stand.

## Current status

| Step | Milestone | State | Next |
|---|---|---|---|
| 0 | Decisions with owner | In progress: D11, D12, D13, D17, D28, D29, D35 answered; D10, D16, D33 open; PDF samples D30, D31 awaited | Backend host (D33) |
| 1 | P0 Foundations | Not started | Start after the owner-answers docs PR merges |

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

