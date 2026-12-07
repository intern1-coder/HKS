# ADR 0002: Next.js + Supabase + Drizzle monorepo, server-authoritative API

Status: **Superseded by ADR 0005** (2026-12-07). Kept for history.

## Context
Single developer, two front ends (staff PWA, marketing website), one database, low running cost,
Claude Code / Antigravity as main tools.

## Decision
- TypeScript, pnpm workspaces: `apps/staff`, `apps/web`, `packages/{contracts,core,db,api,ui,config}`.
- Supabase for Postgres, Auth and Storage (hosted, no server to run); `pg_cron` for the purge job.
- Drizzle ORM over a pooled Postgres connection so multi-table saves run in one transaction.
- All reads and writes go through `/api/*` handlers in `packages/api`; the browser never queries
  tables. The server computes totals, numbers and timestamps and checks one permission per route.
- Contract first: Zod schemas in `packages/contracts` + MSW mocks.

## Options rejected
- Supabase client + RLS policies from the browser: fewer files, but business rules would be split
  between SQL policies, SQL functions and React; harder to test and hand over.
- Separate Python/Node API server: another deployment to run for one developer.

## Consequences
- Clear lanes: backend = `packages/*` except `ui`; frontend = `apps/*` + `packages/ui`.
- Portable: only Auth and Storage are Supabase-specific.
- Serverless functions need the Supabase connection pooler (transaction mode, prepared statements off).
