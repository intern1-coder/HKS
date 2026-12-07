# ADR 0006: Front ends on Vercel, backend on a separate container host

Status: **Proposed** (Vercel accepted by devvvv, 2026-12-07; backend host open as D33)

## Context
The developer chose **Vercel** for hosting. Vercel serves static front ends and short-lived
serverless functions well. Our backend (ADR 0005) is different:

- FastAPI API that keeps database connections open;
- a **Procrastinate worker** that runs all the time (15-day purge, weekly export, enquiry
  notifications, website rebuild);
- **PostgreSQL 16** and **S3-compatible storage** for product images and stored files.

A long-running worker and a database do not run on Vercel. So Vercel covers part of the system,
and the rest needs a second host.

## Decision (proposed)
1. **Vercel** hosts `frontend/staff` (the PWA) and `frontend/web` (the pre-rendered website),
   with a preview URL for every pushed branch.
2. Each Vercel project **rewrites `/api/*` to the backend** (`vercel.json` rewrite to the API's
   URL). The browser then talks to one origin, so the session cookie stays first-party and
   `SameSite=Lax` works on production and on `*.vercel.app` preview URLs. Verified in P0
   (case P0-12).
3. **Backend host (D33, recommended):** one small Linux server in an Indian region (Mumbai or
   Bengaluru) running the same `infra/docker-compose.yml` as local development: API, worker and
   PostgreSQL 16, with a nightly `pg_dump` copied off the server. Files in an S3-compatible
   bucket. Staging is a second Compose project on the same server.
   - Why: identical to local, lowest monthly cost (NFR-10), and the worker runs without limits.
   - Cost of the choice: we patch the server and watch backups ourselves (`plans/DEPLOYMENT.md`).
4. Alternative, if nobody wants to look after a server: a managed container host for the API
   and worker plus a managed PostgreSQL 16. Same images, higher monthly cost, less upkeep.

## Consequences
- `plans/DEPLOYMENT.md` uses Vercel for front ends and branch previews.
- Preview builds point their `/api` rewrite at the staging API (or run with the mock API).
- CORS can stay strict, because browsers call the API through the rewrite on the same origin.
- D33 stays open for the backend host and S3 provider until the developer picks one.
