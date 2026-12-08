---
name: format-lint
description: Run this repo's formatters, linters and type checkers. Use before handing over a branch or whenever asked to clean up formatting or lint problems.
---

# Format and lint

Run both sides; CI runs the same checks.

## Backend (from `backend/`)
```bash
uv run ruff check . ../tests
uv run ruff format --check . ../tests      # drop --check to apply the formatting
uv run mypy app scripts                    # strict
```

## Frontend (from `frontend/`)
```bash
npm run lint         # ESLint
npm run typecheck    # tsc for shared, staff and web
```

## Rules
- Fix the cause; do not silence a rule or add a blanket ignore to get green.
- Keep formatting changes out of feature commits when they touch unrelated files.
- A lint or type error that keeps coming back across sessions belongs in `docs/LESSONS_LEARNED.md`
  (search it first, add an entry after a new fix).
