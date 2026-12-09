## Branches and pull requests
- **Push only to the phase branch** you are working on (the branch chain is in `PROGRESS.md`; each phase branch is cut from the one before it). **Never push to `main`, never force-push** (no `--force`, `-f`, `--force-with-lease`, `+branch`, and no deleting a remote branch). Never delete `main`, other people's branches, or the repository.
- Work on a feature branch named `<phase>/<slice>`, for example `p1/mock-api`, `backend/a2-auth` or `web/c3-products`. Documentation-only changes use `docs/<topic>`.
- **Create a pull request only after the owner explicitly asks for one in that conversation.** If the owner has not answered, wait and do nothing; do not open one "to be helpful". Otherwise push the branch and report the branch name, the commits and the test report to the developer, who reviews it. The agent merges into `main` only when the owner asks for the merge in that conversation.
- A guard hook enforces this (`.claude/hooks/guard-git.cjs`, wired in `.claude/settings.json`): it blocks `git push` to `main` or `master`, force pushes and remote branch deletes. Pull requests (`gh pr create`) and merges (`gh pr merge`) are not blocked: the agent does them when the owner asks for them in that conversation, and not otherwise.
- One milestone slice per branch, kept small enough to review.
- An AI agent merges into `main` only when the owner explicitly asks for that merge in the conversation.
- **Test before merge, always.** Nothing is merged until it is tested:
  1. The agent checks the branch: automated tests green on its latest commit, changes match the milestone in `plans/phases/` and its exit gate, cases in `tests/cases/` updated with evidence. It reports the result to the developer with the branch name.
  2. The developer runs the branch locally (Docker Compose stack and `npm run dev`; the staff app also on a real Android phone and iPhone over the same Wi-Fi) and does the milestone's UAT items (`tests/UAT_CHECKLIST.md`) and manual cases, then records the evidence in `PROGRESS.md`. Development is local only (D54): hosting, preview builds and the phone checks that need HTTPS are done in the deployment phase (`plans/DEPLOYMENT.md`).
  3. Only then does the developer merge the branch. A failing or untested item blocks the merge.
- The handoff checklist in `tests/AGENT_RUNBOOK.md` §9 is filled in the report for every branch.
- Money and bill code (milestones A4 and A5) needs a reviewer who did not write it. While there is only one developer, run an independent `/code-review` pass on the branch and record its result in `PROGRESS.md` before merging.

## No AI attribution
- Do not add any AI attribution anywhere in git history, branch names, commit messages or comments (and in pull request text if the developer opens one).
- No `Co-Authored-By` trailer naming an AI tool, and no "Generated with ..." line. Commit messages contain the plain message only.
- This overrides any default behaviour of the agent tool you use.

## Stay in your lane
- Backend (Phase A) edits only `backend/`, `infra/`, `docs/openapi.json`, `tests/unit`, `tests/integration` and `tests/fixtures`.
- Staff app (Phase B) edits only `frontend/staff`, `frontend/shared` and `tests/e2e/staff`.
- Website (Phase C) edits only `frontend/web` and `tests/e2e/web`; shared components go through `frontend/shared` in a Phase B slice.
- Shared files (`docs/`, `plans/`, `tests/cases/`, `traceability.csv`, `PROGRESS.md`) are edited only for your own slice. If you need another phase to change something, raise it in your branch report to the developer instead of editing it. If an API changes, update `docs/API.md` and regenerate `docs/openapi.json` in the same commit series on the same branch.
- Do not change the tech stack without an ADR in `docs/adr/`.

## Data and safety
- Never commit real customer names, phone numbers, quotations, bills, API keys, tokens or environment files. Use synthetic data only. `.env.example` holds names only, never values.
- No live calls to external APIs in tests or CI. Mock them.
- Money is integer **paise** and weight is integer **grams** in the database, the backend and the API. No floats. The frontend displays server values; it may show a preview from `frontend/shared/preview` while editing or offline, always labelled as a preview, never saved, printed or billed.
- Never guess a pricing, tax, billing or other business rule. Check `docs/00-decisions.md`. If it is open, implement the safe default or disabled path written there and flag it.

## Evidence
- Run the relevant checks before pushing the branch for review. Record the exact commands and any failures in `PROGRESS.md`.
- Update `traceability.csv` with real evidence only. Do not mark anything done without it.
- Testing gates are in `.claude/rules/testing.md`; errors and fixes go in `docs/LESSONS_LEARNED.md` (`.claude/rules/lessons-learned.md`).
