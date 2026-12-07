# Testing strategy

Rules: `.claude/rules/testing.md`. Folder guide and gates: `tests/README.md`. Written cases:
`tests/cases/`. How an agent runs them: `tests/AGENT_RUNBOOK.md`. Manual checks:
`tests/UAT_CHECKLIST.md`. Cross-phase business scenarios: `plans/ACCEPTANCE_CASES.md`.

| Type | Tool | Covers | Runs |
|---|---|---|---|
| Unit | Vitest | `packages/core`: kg.gm parsing, line amounts, totals, round-off, status transitions, expiry, bill eligibility, numbering format, phone normalisation, connection-state thresholds | every commit (CI) |
| Contract | Vitest | every MSW mock and API response validates against `packages/contracts` | CI |
| Integration | Vitest + local Supabase | every route: permission (403), validation (400), 409 rules, server timestamps, number allocation under concurrency, idempotent replay, purge job | CI |
| End to end | Playwright, viewports 360×740 and 390×844, Chromium + WebKit | user flows, PDFs downloaded and text-checked, offline mode | CI on PRs |
| Accessibility | axe in Playwright | every staff screen and website page | CI |
| Performance | Lighthouse CI | website pages; staff app quotation screen | before C6 and go-live |
| Manual UAT | real Android + iPhone | install, share sheet, print, airplane mode, real staff | per milestone |
| Pilot | 2 weeks in the shop | paper book vs app, loading mistakes counted | step 7 |

## Test before merge

Every milestone PR goes through the same gate (`.claude/rules/testing.md`):
agent check on the PR (automated tests, scope vs plan, exit gate, report) → developer tests the
preview build on Android and iPhone and runs the manual cases → evidence in `PROGRESS.md` →
developer merges. Agents never merge.

Errors met while testing are looked up in, and added to, `docs/LESSONS_LEARNED.md`.

Targets: `packages/core` 100% line coverage; every FR in `traceability.csv` linked to at least one
passing case before it is `Done`.

PDF checks: e2e tests extract the PDF text and compare numbers, names and totals with the API
response (no images present, no prices on the loading slip).

Commands (filled in at P0):

```bash
pnpm test              # unit + contract
pnpm test:integration  # needs `pnpm db:start`
pnpm test:e2e          # Playwright
pnpm test:a11y
```
