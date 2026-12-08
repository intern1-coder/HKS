---
name: api-smoke
description: Run quick HTTP smoke checks against the local API after a change to a route, handler or response shape. Use when a branch touches an endpoint.
---

# API smoke checks

Start the local stack, then check each endpoint you touched, plus the health check.
```bash
docker compose -f infra/docker-compose.yml up -d --build --wait    # DB_HOST_PORT=55432 if 5432 is taken
curl -fsS http://localhost:8000/api/health                          # expect {"ok":true}
```
All routes live under `/api`. Their paths, permissions, bodies and error codes are in
`docs/API.md`; the contract file is `docs/openapi.json`. Once auth exists (A1), calls need the
session cookie and the CSRF header described there. While `MOCK_API=true` (before the real
endpoints exist) the routes return the documented stub data.

## What to check for each endpoint
- The status code is the documented one, and a wrong role gives 403 `forbidden_role`, a bad body
  400 `validation_failed`, a stale `version` 409 `version_conflict`.
- Error bodies use the shape `{ "error": { "code", "message", "details" } }`.
- Money fields are whole numbers in paise and weights whole grams (never `245.50`, never strings like
  `"24550"`); times are UTC ISO strings.
- No `gst`, `gstin`, `hsn` or tax-percentage field appears in any request or response (D11, D12).
- The response matches `docs/openapi.json`: after any API change run
  `cd backend && uv run python scripts/export_openapi.py --check` and update `docs/API.md` and the
  regenerated `docs/openapi.json` together.

## Rules
- A smoke failure blocks the branch the same way a failing test does; it is not ignored because the
  unit tests passed.
- Use synthetic data only. Never point these calls at a hosted or production server.
- Turn a useful repeat check into a pytest integration case in `tests/integration` with a case ID in
  `tests/cases/`, rather than leaving it as a one-off `curl`.
