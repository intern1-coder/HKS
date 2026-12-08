---
name: run-tests
description: Run this repo's backend and frontend tests the way CI does. Use before handing over a branch, when verifying a case, or whenever asked to run the tests.
---

# Run tests

Use the project's own commands; do not invent others. Whatever you run here is what goes in the
`PROGRESS.md` entry, with the real result. Exit codes decide; never mark a case Pass without
running it, and never reuse an old result after any file changed.

## Backend (run from `backend/`, `uv` on Python 3.12)
```bash
uv sync --locked
uv run pytest ../tests/unit ../tests/integration -m "not s3"   # what the CI backend job runs
uv run pytest ../tests/unit/<file>::<test>                     # one test while fixing
```
Integration tests need the local stack and a database whose name ends in `_test`:
```bash
docker compose -f infra/docker-compose.yml up -d --build --wait
```
If another Postgres already owns host port 5432, run Compose with `DB_HOST_PORT=55432` and set
`DATABASE_URL` and `TEST_DATABASE_URL` to that port. The S3 tests (marker `s3`) talk to the local
SeaweedFS on `localhost:8333` and run in the CI docker job:
```bash
uv run pytest ../tests/integration -m s3 -v
```

## Frontend (run from `frontend/`)
```bash
npm ci
npm test                 # Vitest, including the golden rule cases
npx playwright install chromium   # once per machine
npm run test:e2e         # Playwright, tests/e2e/staff and tests/e2e/web
```

## Rules
- Prefer the narrowest command while fixing; run the milestone's full set once before marking done.
- A failing test is fixed, never skipped, deleted or weakened. A wrong test is fixed in its own
  commit with the reason.
- Synthetic data only, never production data; no live calls to outside services.
- Record commands, results and failures in `PROGRESS.md` and the evidence in the case rows of
  `tests/cases/`.
