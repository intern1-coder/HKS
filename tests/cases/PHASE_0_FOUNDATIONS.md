# Test cases: Phase 0 (foundations)

Format and rules: `tests/README.md`. All start as `Not run`.

| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| P0-01 | — | manual | Fresh clone; `docker compose -f infra/docker-compose.yml up -d` | PostgreSQL 16 and MinIO healthy | Not run | |
| P0-02 | — | manual | `cd backend && uv sync --locked`; `cd frontend && npm ci` | both install with no errors | Not run | |
| P0-03 | — | manual | `uv run ruff check . && uv run mypy app`; `npm run lint && npm run typecheck` | all exit 0 | Not run | |
| P0-04 | — | int | `uv run pytest ../tests/integration -k smoke` | connects to `lakshmi_test`; main and test databases both exist | Not run | |
| P0-05 | — | unit | `uv run pytest ../tests/unit` and `npm test` with one sample test each | 1 passed each | Not run | |
| P0-06 | — | e2e | `npm run test:e2e` with one smoke test per front end | staff app and website load, title correct | Not run | |
| P0-07 | — | int | GET `http://localhost:8000/api/health` | 200 `{ok:true}` | Not run | |
| P0-08 | — | manual | Push a branch | CI runs ruff, mypy, pytest, ESLint, tsc, Vitest, Playwright; all green | Not run | |
| P0-09 | — | manual | Open the branch's Vercel preview URLs | staff app and website load over HTTPS | Not run | |
| P0-10 | NFR-05 | manual | `git grep` for keys; check `.env.example` | no secret values committed; names only | Not run | |
| P0-11 | — | manual | Commands section in `CLAUDE.md` | matches the real scripts | Not run | |
| P0-12 | NFR-05 | manual | On a Vercel preview URL, sign in to the staff app (`/api/*` rewritten to staging) | session cookie set on the preview origin; signed-in calls work; no CORS errors (ADR 0006) | Not run | |
