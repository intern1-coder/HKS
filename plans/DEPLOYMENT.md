# Deployment and how to see the output

Stack: ADR 0005. Hosting: ADR 0006. Front ends on Vercel (D28); backend host open (D33), this is the default plan.

## Environments

| Env | Backend (API + worker) | Database / files | Front ends | Use | Data |
|---|---|---|---|---|---|
| Local | `docker compose -f infra/docker-compose.yml up -d` | PostgreSQL 16 + SeaweedFS in Docker | `npm run dev -w staff` (:5173), `npm run dev -w web` (:5174) | development, tests | seed (synthetic) |
| Staging | Docker Compose on one small server (`api-staging.<domain>`) | PostgreSQL in the same Compose, SeaweedFS or a staging bucket | Vercel preview URL per pushed branch, `/api/*` rewritten to the staging API | phone testing, owner demos | seed (synthetic) |
| Production | API + worker containers (D33) | PostgreSQL 16 with daily backups; S3 bucket (D33) | Vercel: `staff.<domain>`, `www.<domain>` [D23] | live | real |

Front-end branch previews: Vercel builds `frontend/staff`
and `frontend/web` for every pushed branch and shows the preview URLs in the Vercel dashboard (and on the branch's commit status in GitHub). Backend changes reach staging after
merge; a backend branch the staff app depends on is tested locally, or deployed to staging from the
branch on request.

## Seeing the output at each step

| What | Where |
|---|---|
| Local staff app on your phone | `npm run dev -w staff -- --host`, open `http://<laptop-LAN-IP>:5173` on the same Wi-Fi (install needs HTTPS: use the preview URL for install tests) |
| API docs | `http://localhost:8000/docs` (FastAPI Swagger UI) locally; on staging at `/docs` behind staff login |
| Every branch | preview URLs from Vercel for that branch; open on Android + iPhone and install |
| Database | `docker compose -f infra/docker-compose.yml exec db psql -U lakshmi`, or pgAdmin/DBeaver on localhost |
| Files | SeaweedFS master UI `http://localhost:9333`, S3 API `http://localhost:8333` locally |
| Jobs | `job_runs` table; Procrastinate shell (`uv run procrastinate --app=app.workers.app shell`) |
| Designs | Figma prototype link in `docs/DESIGN.md` |
| Errors | Sentry project |
| Test reports | pytest and Playwright HTML reports as CI artifacts |

For the owner: send the preview link with three lines on what to try.

## Environment variables (names only; values never in git)

| Variable | Used by | Purpose |
|---|---|---|
| `APP_ENV` | all | `local` / `staging` / `production` |
| `DATABASE_URL` | api, worker | `postgresql+asyncpg://…` |
| `TEST_DATABASE_URL` | tests | database name must end in `_test` |
| `SESSION_SECRET` | api | HMAC for session and CSRF tokens |
| `CORS_ORIGINS` | api | staff and website origins |
| `S3_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | api, worker | object storage (SeaweedFS locally) |
| `S3_BUCKET_CATALOG`, `S3_BUCKET_PRIVATE` | api, worker | product images (public read), exports (private) |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | worker, staff | Web Push |
| `TURNSTILE_SECRET_KEY`, `VITE_TURNSTILE_SITE_KEY` | api, web | spam protection |
| `WEBSITE_BUILD_HOOK_URL` | worker | rebuild the pre-rendered website when the catalog changes (D32) |
| `VITE_API_BASE_URL` | staff, web | API address for the front ends |
| `MOCK_API` | api | `true` serves the A0 stubs |
| `SENTRY_DSN`, `VITE_SENTRY_DSN` | all | errors (optional) |

## Release (test before merge applies to every step)

1. Merge to `main` only after the test-before-merge gate (agent check + developer test of the
   preview build on both phones + evidence in `PROGRESS.md`).
2. Backend: CI builds the images; deploy to staging; production only with the lead's go-ahead.
3. Migrations: `uv run alembic upgrade head` on staging first; on production only after a fresh
   backup. Each migration's branch report has rollback notes.
4. Front ends: before go-live `main` deploys to staging URLs; after go-live (step 7) to production.
5. Tag `v0.<step>.0`; note it in `PROGRESS.md`.
6. Rollback: redeploy the previous image or static build; database per the migration's notes.

## API image
Python 3.12 slim image built from `infra/`. It installs WeasyPrint's system libraries (Pango,
HarfBuzz) for PDFs (ADR 0007); fonts are bundled in `backend/app/pdf/fonts/`. CI renders the
sample fixtures in this image to prove it works (case A4-26).

## Backups
Daily `pg_dump` of production kept 30 days off the server (or the managed database's backups),
weekly CSV export in the private bucket, versioning on for the catalog bucket. Restore is
rehearsed before go-live (`plans/GO_LIVE.md`).
