# Deployment and how to see the output

Stack: ADR 0005. Hosting: ADR 0006, **deferred to the deployment phase** (D54).

## Development phase (now): local only

All development and testing happen locally. Nothing about hosting, branch previews or deployment
is set up, tested or required during development, and no milestone waits for it.

- Run: `docker compose -f infra/docker-compose.yml up -d` (PostgreSQL 16, SeaweedFS, API), then
  `npm run dev -w staff` (:5173) and `npm run dev -w web` (:5174). Commands in `CLAUDE.md`.
- Test: the automated checks in `tests/AGENT_RUNBOOK.md`, locally and in CI on every push.
- Developer check before merge: run the branch locally; open the staff app on desktop Chrome and
  on a phone on the same Wi-Fi (`npm run dev -w staff -- --host`, `http://<laptop-LAN-IP>:5173`).
- Checks that need HTTPS on a phone (install to the home screen, "New version available", push
  notifications) are tried on desktop Chrome at `http://localhost` (a secure origin) during
  development and done on real phones in the deployment phase.
- The app has exactly two front ends, `frontend/staff` and `frontend/web`. In the deployment phase
  each becomes its own project in the client's own Vercel account (example host, D28). The
  `vercel.json` files in those folders are kept ready for that and are not used now.

## Deployment phase (later)

Everything below is the plan for the deployment phase. Host names are examples, not decisions
(Vercel, Render, Supabase or a small server); they are picked and tested on the real hosts then.

### Environments

| Env | Backend (API + worker) | Database / files | Front ends | Use | Data |
|---|---|---|---|---|---|
| Local | `docker compose -f infra/docker-compose.yml up -d` | PostgreSQL 16 + SeaweedFS in Docker | `npm run dev -w staff` (:5173), `npm run dev -w web` (:5174) | development, tests | seed (synthetic) |
| Staging (deployment phase) | Docker Compose on one small server (`api-staging.<domain>`) | PostgreSQL in the same Compose, SeaweedFS or a staging bucket | Vercel preview URL per pushed branch, `/api/*` rewritten to the staging API | phone testing, owner demos | seed (synthetic) |
| Production (deployment phase) | API + worker containers (D33) | PostgreSQL 16 with daily backups; S3 bucket (D33) | Two Vercel projects (example): `staff.<domain>`, `www.<domain>` [D23] | live | real |

Front-end branch previews (deployment phase): Vercel builds `frontend/staff`
and `frontend/web` for every pushed branch and shows the preview URLs in the Vercel dashboard (and on the branch's commit status in GitHub). Backend changes reach staging after
merge; a backend branch the staff app depends on is tested locally, or deployed to staging from the
branch on request.

### Seeing the output at each step

| What | Where |
|---|---|
| Local staff app on your phone | `npm run dev -w staff -- --host`, open `http://<laptop-LAN-IP>:5173` on the same Wi-Fi (install needs HTTPS: install tests wait for the deployment phase, or use desktop Chrome on `localhost`) |
| API docs | `http://localhost:8000/docs` (FastAPI Swagger UI) locally; on staging at `/docs` behind staff login |
| Every branch | development: run it locally (above). Deployment phase: preview URLs from Vercel for that branch; open on Android + iPhone and install |
| Database | `docker compose -f infra/docker-compose.yml exec db psql -U lakshmi`, or pgAdmin/DBeaver on localhost |
| Files | SeaweedFS master UI `http://localhost:9333`, S3 API `http://localhost:8333` locally |
| Jobs | `job_runs` table; Procrastinate shell (`uv run procrastinate --app=app.workers.app shell`) |
| Designs | Figma prototype link in `docs/DESIGN.md` |
| Errors | Sentry project |
| Test reports | pytest and Playwright HTML reports as CI artifacts |

For the owner: during development, show the app on the laptop or a phone on the same Wi-Fi; in
the deployment phase, send the preview link with three lines on what to try.

### Environment variables (names only; values never in git)

| Variable | Used by | Purpose |
|---|---|---|
| `APP_ENV` | all | `local` / `staging` / `production` |
| `DATABASE_URL` | api, worker | `postgresql+asyncpg://…` |
| `TEST_DATABASE_URL` | tests | database name must end in `_test` |
| `SESSION_SECRET` | api | HMAC for session and CSRF tokens |
| `CORS_ORIGINS` | api | staff and website origins |
| `S3_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | api, worker | object storage (SeaweedFS locally) |
| `S3_BUCKET_CATALOG`, `S3_BUCKET_PRIVATE` | api, worker | catalog bucket (unused since D57), exports (private) |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | worker, staff | Web Push |
| `TURNSTILE_SECRET_KEY`, `VITE_TURNSTILE_SITE_KEY` | api, web | spam protection |
| `WEBSITE_BUILD_HOOK_URL` | worker | rebuild the pre-rendered website when the catalog changes (D32) |
| `VITE_API_BASE_URL` | staff, web | API address for the front ends |
| `MOCK_API` | api | `true` serves the A0 stubs |
| `SENTRY_DSN`, `VITE_SENTRY_DSN` | all | errors (optional) |

### Release (deployment phase; test before merge applies to every step)

During development, merging to `main` deploys nothing: merge after the agent check and the
developer's local test (`.claude/rules/git-workflow.md`). From the deployment phase on:

1. Merge to `main` only after the test-before-merge gate (agent check + developer test of the
   preview build on both phones + evidence in `PROGRESS.md`).
2. Backend: CI builds the images; deploy to staging; production only with the lead's go-ahead.
3. Migrations: `uv run alembic upgrade head` on staging first; on production only after a fresh
   backup. Each migration's branch report has rollback notes.
4. Front ends: before go-live `main` deploys to staging URLs; after go-live (step 7) to production.
5. Tag `v0.<step>.0`; note it in `PROGRESS.md`.
6. Rollback: redeploy the previous image or static build; database per the migration's notes.

### API image
Python 3.12 slim image built from `infra/`. It installs WeasyPrint's system libraries (Pango,
HarfBuzz) for PDFs (ADR 0007); fonts are bundled in `backend/app/pdf/fonts/`. CI renders the
sample fixtures in this image to prove it works (case A4-26).

### Backups (deployment phase)
Daily `pg_dump` of production kept 30 days off the server (or the managed database's backups),
weekly CSV export in the private bucket, versioning on for the catalog bucket. Restore is
rehearsed before go-live (`plans/GO_LIVE.md`).
