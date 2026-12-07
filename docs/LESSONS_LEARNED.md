# Lessons learned (errors and their fixes)

Every error met during development, with its fix, so the same error is never debugged twice.
Rules: `.claude/rules/lessons-learned.md`.

**Before debugging:** search this file for the error text or a keyword, for example
`grep -n -i "asyncpg" docs/LESSONS_LEARNED.md`, or search for a tag like `#alembic`.
**After fixing a new error:** add an entry at the top of "Entries" before the milestone is marked
done. If a known fix did not work, update that entry instead of adding a duplicate.

## Tags

`#setup` `#docker` `#uv` `#npm` `#vite` `#pwa` `#ios` `#android` `#fastapi` `#sqlalchemy` `#alembic`
`#postgres` `#minio` `#s3` `#procrastinate` `#auth` `#api` `#money` `#pdf` `#offline` `#push` `#ci`
`#pytest` `#playwright` `#vitest` `#deploy` `#website`
Add a new tag here when no existing one fits.

## Entry format

Copy this block, newest first. Keep the error text exact so a search finds it.

```
### L-<nnn> · <short title>
- Date: YYYY-MM-DD · Milestone: <e.g. A4> · Tags: #tag #tag
- Error / symptom: `<exact error message or what you saw>`
- Where: <command, file, screen, device>
- Root cause: <why it happened>
- Fix: <exact steps, commands or code change; commit or PR link>
- Prevention: <test case ID added, rule, config, or check>
- Seen again: <dates this fix was reused, if any>
```

## Entries

### L-001 · Integration tests fail: test database does not exist (example)
- Date: 2026-12-07 · Milestone: example (written before coding, to show the format) · Tags: #pytest #postgres #docker
- Error / symptom: `asyncpg.exceptions.InvalidCatalogNameError: database "lakshmi_test" does not exist`
- Where: `uv run pytest ../tests/integration` right after `docker compose up` on a fresh machine.
- Root cause: the PostgreSQL container only creates the main database; the test database is
  never created.
- Fix: add `infra/postgres-init/01-create-test-db.sql` (`CREATE DATABASE lakshmi_test;`), mount it
  at `/docker-entrypoint-initdb.d/` in `infra/docker-compose.yml`, then
  `docker compose -f infra/docker-compose.yml down -v && docker compose -f infra/docker-compose.yml up -d`.
- Prevention: case P0-04 checks both databases exist; integration tests refuse to run unless the
  database name ends in `_test`.
- Seen again: —
