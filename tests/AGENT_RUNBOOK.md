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

## 3. Run the automated checks

```bash
pnpm install --frozen-lockfile
pnpm lint && pnpm typecheck
pnpm test                      # unit + contract
pnpm db:start && pnpm db:reset # local Supabase with seed (integration milestones)
pnpm test:integration
pnpm test:e2e                  # staff/web milestones
pnpm test:a11y                 # screens milestones
```

Run only what the milestone needs (the case `Type` column says). While fixing, re-run only the
failing tests; before marking the milestone done, run its full set once.

## 4. Update the cases
For each case: set `Result` and `Evidence` (test name and the pass line, or failure summary).
Manual cases you cannot perform (real phones) stay `Not run` and are listed for the developer.

## 5. Record in PROGRESS.md
Add an entry at the top:

```
## <date> — <milestone> <title> (branch `<branch>`)
Owner: <name/agent>. FR IDs: <list>. Decisions applied: <Dxx or none>.
### Change
- <files/areas changed, one line each>
### Commands and results
| Command | Result |
|---|---|
| pnpm test | 84 passed |
### Cases
<n> Pass, <n> Fail, <n> Blocked, <n> Not run (manual: <IDs>)
### Blockers / next step
- ...
```

## 6. Update traceability.csv
Only for FR IDs whose cases all Pass: `Status` = `Done`, `Evidence` = case IDs + test files.
Partly covered → `In progress` with what is missing. Never `Done` without evidence.

## 7. Report
Tell the developer: milestone, pass/fail counts, failing case IDs with one-line reasons, manual
UAT items waiting for them, and whether the exit gate in `plans/IMPLEMENTATION.md` is met.
Do not start the next milestone yourself unless the developer asks after seeing the report.
