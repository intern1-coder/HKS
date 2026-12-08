<!-- Only used if the developer opens a pull request themselves. Agents never open pull
     requests: they push a branch and send the handoff in tests/AGENT_RUNBOOK.md §9. -->

## Milestone
<!-- e.g. A4 Quotations (plans/phases/PHASE_A_BACKEND.md) -->

## FR IDs
<!-- e.g. FR-20, FR-21 -->

## What changed
-

## Decisions applied
<!-- Dxx from docs/00-decisions.md, or none -->

## Checklist
- [ ] Test cases written first in `tests/cases/` and all Pass (IDs: )
- [ ] Backend: `ruff`, `mypy`, `pytest` green; frontend: `npm run lint`, `typecheck`, `test` green; e2e as needed
- [ ] UAT items ticked on Android and iPhone (local, over Wi-Fi) where listed
- [ ] `PROGRESS.md` entry with commands and results
- [ ] `traceability.csv` updated with evidence
- [ ] Alembic migration has a working downgrade and forward/rollback notes (if any)
- [ ] `docs/API.md` + regenerated `docs/openapi.json` updated together (if API changed)
- [ ] Screenshots at 390 px (screens) and Figma frame link
- [ ] Errors fixed in this milestone recorded in `docs/LESSONS_LEARNED.md` (IDs: )
- [ ] Independent review recorded (A4, A5 only)

## Test before merge
- [ ] Agent check passed and handoff report received (tests, scope, exit gate)
- [ ] Developer tested the branch locally on Android: <device, date>
- [ ] Developer tested the branch locally on iPhone: <device, date>
- [ ] Milestone cases and UAT items recorded in `PROGRESS.md`
- [ ] Merged by the developer only after all of the above
