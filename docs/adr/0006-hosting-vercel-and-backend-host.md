# ADR 0006: Front ends on Vercel, backend on a separate container host

Status: **Deferred to deployment phase** (D54, devvvv, 2026-12-08). Nothing in this ADR is set up
or tested during development; all development and testing run locally. The hosts named here
(Vercel, a small server, Render, Supabase) are **examples, not decisions**. This is the starting
plan for the deployment phase, where it is confirmed and tested on the real hosts.

## Context
The developer named **Vercel** as the likely front-end host (2026-12-07); it is confirmed only
in the deployment phase, in the client's own Vercel account. Vercel serves static front ends and short-lived
serverless functions well. Our backend (ADR 0005) is different:

- FastAPI API that keeps database connections open;
- a **Procrastinate worker** that runs all the time (15-day purge, weekly export, enquiry
  notifications, website rebuild);
- **PostgreSQL 16** and **S3-compatible storage** for product images and stored files.

A long-running worker and a database do not run on Vercel. So Vercel covers part of the system,
and the rest needs a second host.

## Plan for the deployment phase (not decided)
1. The app has exactly two front ends. **Vercel** (example) hosts `frontend/staff` (the PWA)
   and `frontend/web` (the pre-rendered website) as **two separate projects in the client's own
   Vercel account**, with a preview URL for every pushed branch once that account exists.
2. Each Vercel project **rewrites `/api/*` to the backend** (`vercel.json` rewrite to the API's
   URL). The browser then talks to one origin, so the session cookie stays first-party and
   `SameSite=Lax` works on production and on `*.vercel.app` preview URLs. Verified in the
   deployment phase (case P0-12).
3. **Backend host (D33, one example):** one small Linux server in an Indian region (Mumbai or
   Bengaluru) running the same `infra/docker-compose.yml` as local development: API, worker and
   PostgreSQL 16, with a nightly `pg_dump` copied off the server. Files in an S3-compatible
   bucket. Staging is a second Compose project on the same server.
   - Why: identical to local, lowest monthly cost (NFR-10), and the worker runs without limits.
   - Cost of the choice: we patch the server and watch backups ourselves (`plans/DEPLOYMENT.md`).
4. Another example, if nobody wants to look after a server: a managed container host for the
   API and worker (such as Render) plus a managed PostgreSQL 16 (such as Supabase). Same images, higher monthly cost, less upkeep.

## Consequences
- During development (now): no hosting, previews or deploy steps. Developers and agents run and
  test everything locally (`plans/DEPLOYMENT.md`, "Development phase").
- In the deployment phase: `plans/DEPLOYMENT.md` "Deployment phase" section applies; preview
  builds point their `/api` rewrite at the staging API (or run with the mock API).
- CORS can stay strict, because browsers call the API through the rewrite on the same origin.
- D28 and D33 are listed under "Deferred to deployment phase" in `docs/00-decisions.md`.
