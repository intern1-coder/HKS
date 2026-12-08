# Test cases: Phase 0 (foundations)

Format and rules: `tests/README.md`. All start as `Not run`.

| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| P0-01 | — | manual | Fresh clone; `docker compose -f infra/docker-compose.yml up -d` | PostgreSQL 16 and SeaweedFS (S3) healthy, buckets created | Pass | 2026-12-08: `docker compose ... down -v` then `up -d --build --wait`: db, s3 (SeaweedFS, D53) and api healthy; `s3-init` created `lakshmi-catalog`, `lakshmi-private`; boto3 put/get/delete round trip OK |
| P0-02 | — | manual | `cd backend && uv sync --locked`; `cd frontend && npm ci` | both install with no errors | Pass | `uv sync --locked`: 62 packages checked; `npm ci`: installed with no errors, 0 vulnerabilities |
| P0-03 | — | manual | `uv run ruff check . && uv run mypy app`; `npm run lint && npm run typecheck` | all exit 0 | Pass | `ruff check . ../tests` All checks passed; `ruff format --check` 23 files formatted; `mypy app scripts` no issues in 10 files; `npm run lint` and `npm run typecheck` exit 0 |
| P0-04 | — | int | `uv run pytest ../tests/integration -k smoke` | connects to `lakshmi_test`; main and test databases both exist | Pass | `pytest ../tests/integration -k smoke`: 3 passed; `test_smoke_connects_to_test_database` sees `lakshmi_test`, both databases, server 16.x |
| P0-05 | — | unit | `uv run pytest ../tests/unit` and `npm test` with one sample test each | 1 passed each | Pass | `pytest ../tests/unit`: 9 passed (sample + SAMPLE catalog rules); `npm test` (Vitest): 3 passed in `shared/src/index.test.ts` |
| P0-06 | — | e2e | `npm run test:e2e` with one smoke test per front end | staff app and website load, title correct | Pass | `npm run test:e2e`: 2 passed (`staff app loads`, `website loads`, titles checked; Chromium) |
| P0-07 | — | int | GET `http://localhost:8000/api/health` | 200 `{ok:true}` | Pass | `curl localhost:8000/api/health` → 200 `{"ok":true}` from the API container; also `test_smoke_health_endpoint` |
| P0-08 | — | manual | Push a branch | CI runs ruff, mypy, pytest, ESLint, tsc, Vitest, Playwright; all green | Not run | CI workflow `.github/workflows/ci.yml` added (backend, frontend, docker jobs); result recorded after the push |
| P0-09 | — | manual | Open the branch's Vercel preview URLs | staff app and website load over HTTPS | Not run | Developer: create the two Vercel projects (root `frontend/staff`, `frontend/web`) and open the branch previews |
| P0-10 | NFR-05 | manual | `git grep` for keys; check `.env.example` | no secret values committed; names only | Pass | `git grep` for key/secret/token/password values: no matches; `.env.example` has names only; Compose holds local-only defaults |
| P0-11 | — | manual | Commands section in `CLAUDE.md` | matches the real scripts | Pass | CLAUDE.md commands run as written in this session (SeaweedFS note, `npx playwright install chromium` added) |
| P0-12 | NFR-05 | manual | On a Vercel preview URL, sign in to the staff app (`/api/*` rewritten to staging) | session cookie set on the preview origin; signed-in calls work; no CORS errors (ADR 0006) | Blocked | D33: no staging backend host yet, so there is no `/api/*` rewrite target; `vercel.json` has the SPA fallback only |
| P0-13 | — | unit | `uv run pytest ../tests/unit/test_sample_catalog.py`; `uv run python scripts/seed.py --skip-db` | SAMPLE catalog (D38) is labelled sample, covers all 14 categories, money in integer paise, weights in integer grams, pipes have 12 ft/20 ft, sheets have sizes; bad files rejected | Pass | 8 passed; seed prints "Catalog OK: 14 categories, 50 products, 119 variants" and the SAMPLE note |
