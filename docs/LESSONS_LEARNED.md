# Lessons learned (errors and their fixes)

Every error met during development, with its fix, so the same error is never debugged twice.
Rules: `.claude/rules/lessons-learned.md`.

**Before debugging:** search this file for the error text or a keyword, for example
`grep -n -i "pooler" docs/LESSONS_LEARNED.md`, or search for a tag like `#supabase`.
**After fixing a new error:** add an entry at the top of "Entries" before the milestone is marked
done. If a known fix did not work, update that entry instead of adding a duplicate.

## Tags

`#setup` `#pnpm` `#nextjs` `#pwa` `#ios` `#android` `#supabase` `#drizzle` `#migration` `#auth`
`#rls` `#api` `#money` `#pdf` `#offline` `#push` `#ci` `#playwright` `#vitest` `#deploy` `#website`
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

### L-001 · Prepared statement errors through the Supabase pooler (example)
- Date: 2026-12-07 · Milestone: example (written before coding, to show the format) · Tags: #supabase #drizzle #deploy
- Error / symptom: `prepared statement "s1" already exists` on API calls after deploying to a
  serverless host.
- Where: any `/api/*` route on the preview deployment; works locally.
- Root cause: the Supabase connection pooler in transaction mode does not support prepared
  statements, and the Postgres driver uses them by default.
- Fix: create the client with prepared statements off, e.g. `postgres(DATABASE_URL, { prepare: false })`,
  and use the pooler connection string (port 6543) in `DATABASE_URL` for hosted environments.
- Prevention: `docs/adr/0002-stack.md` notes it; an integration test runs against the pooler
  string in CI before A1 is marked done.
- Seen again: —
