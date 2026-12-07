# Progress

Newest entry first. Record date, milestone, FR IDs, changed files, the exact commands run and
their results, blockers, reviewer and next step (format: `tests/AGENT_RUNBOOK.md` §5).
This file is how the next developer or Claude session knows where things stand.

## Current status

| Step | Milestone | State | Next |
|---|---|---|---|
| 0 | Decisions with owner | In progress: D10, D16, D17 needed first; PDF samples D30, D31 awaited | Owner meeting |
| 1 | P0 Foundations | Not started | Start after this docs PR merges |

## 2026-12-07 — Planning docs (branch `docs/project-plan`)

Owner: devvvv. Reviewer: devvvv. FR IDs: none implemented (planning only).

### Change
- `CLAUDE.md`, `README.md`, `PROJECT_SPEC.md`: overview and entry points.
- `.claude/rules/git-workflow.md` (adapted from the team's rules file) and `.claude/rules/testing.md`.
- `docs/`: decision register, PRD, architecture, database, API contract, business rules, screens,
  exports, security, design workflow, product catalog, ADRs 0001–0004.
- `plans/`: sequential implementation plan, phases A (backend), B (staff app), C (website),
  testing, deployment, go-live, acceptance cases.
- `tests/`: README, agent runbook, UAT checklist, written cases for P0, A0–A8, B1–B7, C1–C6.
- `traceability.csv`: every FR/NFR with milestone and test intent, all `Not started`.
- Test-before-merge gate (agent check, then developer tests the preview build on phones, then merge) in the rules, runbook, plans and PR template.
- `docs/LESSONS_LEARNED.md` + `.claude/rules/lessons-learned.md`: search known fixes before debugging; record new ones.
- `plans/GITHUB_WATCHER.md`: optional watcher for the developer's own Claude Code session.

### Commands and results
| Command | Result |
|---|---|
| (none) | Docs only; no code to run |

### Blockers / next step
- Owner to answer D10 (pipe pricing), D16 (who approves), D17 (login), and send PDF formats.
- Next: P0 on branch `chore/p0-foundations`.
