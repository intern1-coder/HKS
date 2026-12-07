# Testing strategy

Rules: `.claude/rules/testing.md`. Folder guide and gates: `tests/README.md`. Written cases:
`tests/cases/`. How an agent runs them: `tests/AGENT_RUNBOOK.md`. Manual checks:
`tests/UAT_CHECKLIST.md`. Cross-phase business scenarios: `plans/ACCEPTANCE_CASES.md`.

| Type | Tool | Covers | Runs |
|---|---|---|---|
| Unit (backend) | pytest | `backend/app/domain`: kg.gm parsing, line amounts, totals, round-off, status transitions, expiry, bill eligibility, numbering format, phone normalisation, connection-state thresholds | every commit (CI) |
| Golden rules | pytest + Vitest | the same `tests/fixtures/rules/*.json` cases run against the Python rules and the TypeScript preview copy; both must match exactly | CI |
| Contract | pytest + script | `docs/openapi.json` is up to date; mock (`MOCK_API=true`) and real responses validate against it | CI |
| Unit (frontend) | Vitest + Testing Library | components, forms, quantity inputs, connection-state logic, outbox | CI |
| Integration | pytest + httpx against PostgreSQL 16 and MinIO in Docker Compose | every route: permission (403), CSRF, validation (400), 409 rules, server timestamps, number allocation under concurrency, idempotent replay, Procrastinate tasks (purge, export, push mocked) | CI |
| End to end | Playwright, viewports 360×740 and 390×844, Chromium + WebKit | user flows, PDFs downloaded and text-checked, offline mode | CI on every pushed branch |
| Accessibility | axe in Playwright | every staff screen and website page | CI |
| Performance | Lighthouse CI | website pages; staff app quotation screen | before C6 and go-live |
| Manual UAT | real Android + iPhone | install, share sheet, print, airplane mode, real staff | per milestone |
| Pilot | 2 weeks in the shop | paper book vs app, loading mistakes counted | step 7 |

## Test before merge

Every milestone branch goes through the same gate (`.claude/rules/testing.md`):
agent check on the branch (automated tests, scope vs plan, exit gate, report) → developer tests the
preview build on Android and iPhone and runs the manual cases → evidence in `PROGRESS.md` →
developer merges. Agents never merge.

Errors met while testing are looked up in, and added to, `docs/LESSONS_LEARNED.md`.

Targets: `backend/app/domain` 100% line coverage; every FR in `traceability.csv` linked to at least one
passing case before it is `Done`.

PDF checks: e2e tests extract the PDF text and compare numbers, names and totals with the API
response (no images present, no prices on the loading slip).

Commands (confirmed at P0):

```bash
docker compose -f infra/docker-compose.yml up -d
cd backend && uv run pytest ../tests/unit ../tests/integration
uv run python scripts/export_openapi.py --check
cd ../frontend && npm test            # Vitest incl. golden rule cases
npm run test:e2e                      # Playwright
npm run test:a11y                     # axe via Playwright
```
