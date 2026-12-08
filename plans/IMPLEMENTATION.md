# Sequential delivery plan

One developer, one milestone at a time. Each milestone requires written test cases, passing
tests, recorded evidence (`PROGRESS.md`, `traceability.csv`) and one small feature
branch. **Do not start the next step until the exit gate of the current one is met**
(`.claude/rules/testing.md`). Milestone details: `plans/phases/`.

| Step | Milestones | Deliverables | Exit gate |
|---|---|---|---|
| 0 | — (lead) | Owner answers blocking decisions (D10, D16, D17); product list and photos started; quotation/bill PDF samples requested | Decisions recorded in `docs/00-decisions.md` (answered or safe default accepted) |
| 1 | P0 | `infra/docker-compose.yml` (PostgreSQL 16, SeaweedFS), `backend/` FastAPI skeleton with `uv`, `frontend/` npm workspaces with Vite apps, Ruff/mypy/ESLint, pytest/Vitest/Playwright, CI, `.env.example`. Front-end hosts, branch previews, the `/api` rewrite and a staging server are deferred to the deployment phase (D54) | `tests/cases/PHASE_0_FOUNDATIONS.md` all Pass except the cases marked "Deferred to deployment phase"; empty staff app and website run locally |
| 2 | A0 | Every endpoint in `docs/API.md` stubbed in FastAPI behind `MOCK_API=true`; `docs/openapi.json` exported; typed client generated in `frontend/shared` | Contract cases Pass; staff app can run fully on the mock API |
| 3 | A1, A2 → B1, B2 | Backend skeleton, auth, roles, users; staff app shell, PWA install, login, users screen | Cases A1–A2, B1–B2 Pass; app installed on Android + iPhone (UAT) |
| 4 | A3 → B3 | Catalog API + storage; catalog screens, gallery, admin catalog | Cases A3, B3 Pass; owner adds a product with photos on a phone |
| 5 | A4 → B4 | Quotation rules, numbering, save/confirm/approve/cancel, events; editor, review, PDF, list, detail | Cases A4, B4 Pass; independent review of A4 recorded |
| 6 | A5 → B5 | Bill drafts (Make bill, direct New bill, edit lines, weights), issue, cancel, bill PDF; bills list, bill editor, bill confirmation | Cases A5, B5 Pass; independent review of A5 recorded |
| 7 | A6 → B6 (part) | Purge job, dashboard, settings; Home and Settings screens; **go-live pilot** (`plans/GO_LIVE.md`) | Cases A6 Pass; 2-week pilot run alongside the paper book |
| 8 | A7, A8 → B6, B7 | Enquiries, push, CSV, sync support; inbox, customers, connection chip, offline outbox, conflicts | Cases A7, A8, B6, B7 Pass |
| 8b | A9 → B8 | Owner reports: weekly/monthly stats, item quantities, bill lists; landscape PDF and Excel | Cases A9, B8 Pass; owner downloads a month's report on a phone |
| 9 | C1–C6 | Marketing website | Cases C1–C6 Pass; website live, real enquiry reaches the app |
| 10 | — | Later: Kannada/Hindi, WhatsApp Business API, store apps | New scope approved in `00-decisions.md` |

"A → B" means: finish and test the backend milestone first, then build the screens on top of it.
During B milestones the app may still use the mock API (`MOCK_API=true`) for endpoints not yet built.

## Working loop for each milestone (single developer)

1. Read the milestone in `plans/phases/`, the FR IDs it covers, and any open decisions.
2. Write or update its test cases in `tests/cases/` (expected results from the docs).
3. Create the branch `<phase>/<slice>` (e.g. `backend/a4-quotations`).
4. Build. Backend before screens. Never invent a field: change `docs/API.md` and regenerate
   `docs/openapi.json` first.
5. Run the checks in `tests/AGENT_RUNBOOK.md`; fix until all cases Pass.
6. Do the UAT items for the milestone locally, on real phones over the same Wi-Fi (items that need
   a hosted HTTPS URL wait for the deployment phase, D54).
7. Record evidence in `PROGRESS.md` and `traceability.csv`; push the branch and send the handoff
   (`tests/AGENT_RUNBOOK.md` §9). No pull request.
8. Test before merge: the agent checks the branch and reports; you test the branch locally (and on
   both phones over Wi-Fi) and record it; then you merge. Tag `v0.<step>.0` at the end of each step.
9. Any error fixed along the way goes into `docs/LESSONS_LEARNED.md`; search it first next time.

## Branch workflow

Feature branches from `main`; one milestone slice per branch, no pull requests; rules in
`.claude/rules/git-workflow.md`. Database changes need a migration with forward and rollback
notes. No destructive migration on staging/production (deployment phase) without a backup and the lead's approval.
No production deploy without the lead's explicit go-ahead.

## Using Claude Code or Antigravity

- Start every session with: "Read CLAUDE.md, then plans/phases/<file>. Work on milestone X only."
- Ask for one milestone per session. Use plan mode for schema or contract changes.
- End every session by asking the agent to update `PROGRESS.md` (what was done, commands, results,
  next step). That entry is how the next developer or session continues.
- Parallel sessions only on different lanes and branches; never two on the same migration.
