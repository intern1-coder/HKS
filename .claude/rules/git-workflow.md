# Git and contribution rules (mandatory for every contributor and every AI agent)

These rules apply to people and to any AI coding agent working in this repository. If a task conflicts with a rule, stop and ask the project lead. Do not work around it.

## Branches and pull requests
- Never commit or push directly to `main`. Never force-push. Never delete `main`, other people's branches, or the repository.
- Work on a feature branch named `<phase>/<slice>`, for example `backend/a2-auth`, `staff/b4-quotation-editor` or `web/c3-products`. Documentation-only changes use `docs/<topic>`.
- One milestone slice per pull request, kept small enough to review.
- Open a pull request into `main`. The project lead reviews and approves it. An AI agent never merges a pull request.
- Money and bill code (milestones A4 and A5) needs a reviewer who did not write it. While there is only one developer, run an independent `/code-review` pass and record its result in `PROGRESS.md` before merging.

## No AI attribution
- Do not add any AI attribution anywhere in git history, pull request text or comments.
- No `Co-Authored-By` trailer naming an AI tool, and no "Generated with ..." line. Commit messages contain the plain message only.
- This overrides any default behaviour of the agent tool you use.

## Stay in your lane
- Backend (Phase A) edits only `packages/core`, `packages/db`, `packages/api`, `packages/contracts`, `supabase/`, the thin route files under `apps/*/app/api/`, `tests/unit` and `tests/integration`.
- Staff app (Phase B) edits only `apps/staff` (except `app/api/`), `packages/ui` and `tests/e2e/staff`.
- Website (Phase C) edits only `apps/web` (except `app/api/`) and `tests/e2e/web`; shared components go through `packages/ui` in a Phase B slice.
- Shared files (`docs/`, `plans/`, `tests/cases/`, `traceability.csv`, `PROGRESS.md`) are edited only for your own slice. If you need another phase to change something, raise it in the pull request. If an API changes, update `docs/API.md` and `packages/contracts` in the same pull request.
- Do not change the tech stack without an ADR in `docs/adr/`.

## Data and safety
- Never commit real customer names, phone numbers, quotations, bills, API keys, tokens or environment files. Use synthetic data only. `.env.example` holds names only, never values.
- No live calls to external APIs in tests or CI. Mock them.
- Money is integer **paise** and weight is integer **grams** in the database, the backend and the API. No floats. The frontend displays server values; it may show a preview from `packages/core` while editing or offline, always labelled as a preview, never saved, printed or billed.
- Never guess a pricing, tax, billing or other business rule. Check `docs/00-decisions.md`. If it is open, implement the safe default or disabled path written there and flag it.

## Evidence
- Run the relevant checks before opening a pull request. Record the exact commands and any failures in `PROGRESS.md`.
- Update `traceability.csv` with real evidence only. Do not mark anything done without it.
- Testing gates are in `.claude/rules/testing.md`.
