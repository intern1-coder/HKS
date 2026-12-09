# CLAUDE.md

Guidance for Claude Code, Antigravity agents and any human developer in this repository.

## Read first, every session
1. `.claude/rules/git-workflow.md`: branches, pull request rule, no AI attribution, lanes, data safety.
2. `.claude/rules/testing.md`: a milestone is not done until its tests pass and evidence is recorded.
3. `.claude/rules/lessons-learned.md`: search `docs/LESSONS_LEARNED.md` before debugging any
   error; add an entry after fixing a new one.
4. `PROGRESS.md`: where the work stands and what is next.
5. The phase file for your milestone in `plans/phases/`.

Work on **one milestone at a time**: build it, test it (`tests/AGENT_RUNBOOK.md`), record the
evidence, then stop and report. Do not start the next milestone unless asked. Agents push only to
the phase branch (the chain is in `PROGRESS.md`), never to `main`, never with a force push, and
they merge only when the owner explicitly asks. A pull request is created only after the owner
explicitly asks for one in that conversation; if the owner has not answered, wait and do nothing. A guard hook
(`.claude/hooks/guard-git.cjs`) blocks pushes to `main` and force pushes; `gh pr create` and `gh pr merge` are allowed. Nothing
is merged until the agent has checked the branch and the developer has tested it locally.
Development and testing are local only; hosting and preview builds wait for the deployment phase
(D54).

## What we are building
**Lakshmi Enterprises** (formerly Hare Krishna Steel), Mysuru, a stainless steel trader.
1. **Staff app** (`frontend/staff`): installable PWA for Android, iPhone and desktop. Catalog,
   quotations, confirm, PDF, edit, approve, editable bill drafts with kg.gm weights, bills from
   approved quotations or direct, 15-day auto-delete, website enquiries, offline fallback. Includes admin.
2. **Marketing website** (`frontend/web`): products from the same catalog (no prices), company
   story, steel guide, light Marwadi touch, request-a-quote form into the staff app.

Build order: backend + staff app first, website last (`plans/IMPLEMENTATION.md`).

## Where things live
| Need | File |
|---|---|
| Summary | `PROJECT_SPEC.md` |
| Decisions (accepted and open, safe defaults) | `docs/00-decisions.md` |
| Requirements with FR/NFR IDs | `docs/PRD.md` |
| Architecture, PWA install, offline design | `docs/ARCHITECTURE.md`, `docs/adr/` |
| Tables | `docs/DATABASE.md` |
| API contract and error codes | `docs/API.md` |
| Money, units, statuses, bills, numbering, 15-day rule | `docs/BUSINESS_RULES.md` |
| Screens (S1–S21, W1–W8) | `docs/UI_UX.md` |
| PDFs and CSV | `docs/EXPORTS.md` |
| Roles and permissions | `docs/SECURITY.md` |
| Stitch + Figma process | `docs/DESIGN.md` |
| Product taxonomy | `docs/PRODUCT_CATALOG.md` |
| Build order and exit gates | `plans/IMPLEMENTATION.md`, `plans/phases/` |
| Local development now; environments, hosting and env var names for the deployment phase | `plans/DEPLOYMENT.md` |
| Test cases, runbook, UAT | `tests/` |
| Requirement → test → status | `traceability.csv` |
| Known errors and their fixes | `docs/LESSONS_LEARNED.md` |
| Optional GitHub watcher (your own Claude Code session) | `plans/GITHUB_WATCHER.md` |
| Claude Code agents, skills and the git guard hook | `.claude/agents/`, `.claude/skills/`, `.claude/hooks/` |

## Non-negotiable rules (details in the files above)
- Money in integer paise, weight in integer grams. No floats. Display `₹1,23,456.00`, `12.345 kg`.
- The server is authoritative for totals, numbers, timestamps, status changes and permissions.
- Business rules live in `backend/app/domain` (Python, pytest); the staff app's labelled preview
  copy in `frontend/shared/preview` must pass the same golden cases in `tests/fixtures/rules/`.
- The browser never queries the database; it calls `/api/*`.
- No images in quotations or bills. Bills only from approved quotations or as direct bills,
  edited as drafts, then issued and rendered from a frozen snapshot.
- Open decision → build the safe default in `docs/00-decisions.md`; never guess.
- API change → `docs/API.md` and the regenerated `docs/openapi.json` on the same branch.
- Stack (ADR 0005): React + TypeScript + Vite (PWA), FastAPI (Python 3.12+), PostgreSQL 16 +
  SQLAlchemy + Alembic, S3 (SeaweedFS locally), Procrastinate, Docker Compose, `uv` and npm.
  Stack change → new ADR first.
- Times stored in UTC, shown in IST.
- Synthetic data only in code, tests and fixtures.

## Commands
Confirmed by milestone P0 (fix here if the real scripts differ):

```bash
docker compose -f infra/docker-compose.yml up -d   # PostgreSQL 16, SeaweedFS (S3), API; worker from A6 (--profile worker)
# another Postgres on port 5432? DB_HOST_PORT=55432 docker compose ... up -d, and point DATABASE_URL / TEST_DATABASE_URL at that port
cd backend
uv sync
uv run alembic upgrade head && uv run python scripts/seed.py
uv run ruff check . && uv run ruff format --check . && uv run mypy app
uv run pytest ../tests/unit ../tests/integration -m "not s3 and not live"   # as the CI backend job
uv run pytest ../tests/integration -m "s3 or live"   # needs the Compose stack (MOCK_API=true is its default)
uv run python scripts/export_openapi.py --check      # docs/openapi.json up to date (drop --check to regenerate)
cd ../frontend
npm ci
npm run dev -w staff        # http://localhost:5173
npm run dev -w web          # http://localhost:5174
npm run lint && npm run typecheck && npm test   # ESLint, tsc, Vitest (incl. golden rule cases)
npm run generate:api        # typed client from docs/openapi.json; npm run check:api fails if stale
npx playwright install chromium   # once per machine
npm run test:e2e            # Playwright (tests/e2e)
```

## Vocabulary
- **Quotation**: statuses `draft`, `confirmed`, `approved`, `billed`, `cancelled`.
- **Bill**: a draft made from an approved quotation (Make bill) or direct (New bill), edited to
  match the items taken, then issued after the items-checked step; own number series; an issued
  bill is never edited, only cancelled and reissued.
- **Enquiry**: quotation request from the website.
- **Length**: pipe or rod length sold as 12 ft or 20 ft. **kg.gm**: weight like `12.345 kg`.
- **Milestone**: P0 (foundations), A0–A9 (backend), B1–B8 (staff app), C1–C6 (website).
