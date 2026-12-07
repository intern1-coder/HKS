# Agent runbook: testing a milestone

For Claude Code (terminal), an Antigravity agent (IDE), or the developer. Follow in order. Do not
skip steps, and do not mark anything Pass that you did not run in this session.

## 1. Prepare
1. Read `CLAUDE.md`, `.claude/rules/git-workflow.md`, `.claude/rules/testing.md`.
2. Open the milestone in `plans/phases/` and its cases in `tests/cases/PHASE_*.md`.
3. Confirm you are on the milestone's branch: `git branch --show-current`.
4. Confirm the previous milestone is complete in `PROGRESS.md`. If not, stop and report.
5. Check `docs/00-decisions.md` for open decisions touching this milestone; tests cover the safe
   default.

## 2. Make sure the cases exist
- Every FR ID of the milestone has at least one case; every 403/409 in `docs/API.md` for its
  routes has a negative case. If missing, add cases first (expected values from the docs) and
  commit them before code.

## 3. When something fails
Before debugging, search `docs/LESSONS_LEARNED.md` for the error text or a tag and try the known
fix first. After fixing a new error, add an entry (`.claude/rules/lessons-learned.md`).

## 4. Run the automated checks

```bash
docker compose -f infra/docker-compose.yml up -d        # PostgreSQL 16, MinIO (integration/e2e)
cd backend && uv sync --locked
uv run ruff check . && uv run ruff format --check . && uv run mypy app
uv run alembic upgrade head && uv run python scripts/seed.py
uv run pytest ../tests/unit                              # backend rules + golden cases
uv run pytest ../tests/integration                       # API milestones
uv run python scripts/export_openapi.py --check
cd ../frontend && npm ci
npm run lint && npm run typecheck && npm test            # Vitest incl. golden cases
npm run test:e2e                                         # staff/web milestones (Playwright)
npm run test:a11y                                        # screen milestones
```

Run only what the milestone needs (the case `Type` column says). While fixing, re-run only the
failing tests; before marking the milestone done, run its full set once.

## 5. Update the cases
For each case: set `Result` and `Evidence` (test name and the pass line, or failure summary).
Manual cases you cannot perform (real phones) stay `Not run` and are listed for the developer.

## 6. Record in PROGRESS.md
Add an entry at the top:

```
## <date> — <milestone> <title> (branch `<branch>`)
Owner: <name/agent>. FR IDs: <list>. Decisions applied: <Dxx or none>.
### Change
- <files/areas changed, one line each>
### Commands and results
| Command | Result |
|---|---|
| uv run pytest ../tests/unit | 84 passed |
### Cases
<n> Pass, <n> Fail, <n> Blocked, <n> Not run (manual: <IDs>)
### Lessons learned
L-<nnn> added/updated, or none
### Blockers / next step
- ...
```

## 7. Update traceability.csv
Only for FR IDs whose cases all Pass: `Status` = `Done`, `Evidence` = case IDs + test files.
Partly covered → `In progress` with what is missing. Never `Done` without evidence.

## 8. Report
Tell the developer: milestone, pass/fail counts, failing case IDs with one-line reasons, manual
UAT items waiting for them, and whether the exit gate in `plans/IMPLEMENTATION.md` is met.
Do not start the next milestone yourself unless the developer asks after seeing the report.

## 9. Check the PR before merge (agent side)
On the milestone's PR: confirm CI is green on the latest commit, the diff stays in the milestone's
lane and scope, every case for the milestone has a result and evidence, `PROGRESS.md`,
`traceability.csv` and `docs/LESSONS_LEARNED.md` are updated, and the PR checklist is ticked
truthfully. Post the report as a PR comment (no AI attribution) and tell the developer what is
left for them: the preview URL to test on phones and the manual cases. Never merge.
