# tests/

Every milestone is tested here before the next one starts. Rule: **build one milestone, test
it, record the evidence, then move on** (`.claude/rules/testing.md`). The same checks are run by
the developer, by Claude Code in the terminal, or by an Antigravity agent in the IDE.

## Layout

```
tests/
├── README.md                this file
├── AGENT_RUNBOOK.md         step-by-step for an AI agent (or you) to run and record checks
├── UAT_CHECKLIST.md         manual checks on a real Android phone and iPhone, per milestone
├── cases/                   written test cases: ID, steps, expected, result, evidence
│   ├── PHASE_0_FOUNDATIONS.md
│   ├── PHASE_A_BACKEND.md
│   ├── PHASE_B_STAFF_APP.md
│   └── PHASE_C_WEBSITE.md
├── unit/                    pytest for backend/app/domain        (created in A1)
├── integration/             pytest + httpx, Docker PostgreSQL/SeaweedFS (created in A1)
├── e2e/staff/               Playwright, staff app               (created in B1)
├── e2e/web/                 Playwright, website                 (created in C2)
└── fixtures/                synthetic data + rules/*.json golden cases (created in A0)
```

Only the Markdown files exist now. Each code folder is created by the milestone shown.

## Case format

Every case in `cases/` is one table row:

| Column | Meaning |
|---|---|
| ID | `<milestone>-<nn>`, e.g. `A4-07`; never reused |
| FR | requirement IDs from `docs/PRD.md` |
| Type | `unit`, `int` (integration), `e2e`, `manual` |
| Steps | what to do, with exact inputs |
| Expected | exact result (paise, grams, status, HTTP code, error `code`) |
| Result | `Not run` · `Pass` · `Fail` · `Blocked (Dxx)` · `Deferred to deployment phase` (needs a hosted URL; does not block a milestone during development, D54) |
| Evidence | test file + name, command summary, screenshot path, or preview URL + device + date |

Automated cases name the test that implements them (`tests/integration/quotations.test.ts >
"approve stamps server time"`), so a reviewer can find it.

## Gate per milestone

A milestone in `plans/IMPLEMENTATION.md` is complete only when its cases are all **Pass**, its UAT
items are ticked, and `PROGRESS.md` and `traceability.csv` hold the evidence. Fail or Blocked
stops the next milestone (see `.claude/rules/testing.md` for the only exception).

## Synthetic data only

Names like "Test Customer 01", phones `+9190000000xx`, town "Testpur", products from the seed.
Never real customers, never the production database.
