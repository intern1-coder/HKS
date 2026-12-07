# Deployment and how to see the output

## Environments

| Env | Database | Hosting | Use | Data |
|---|---|---|---|---|
| Local | Supabase CLI (Docker) | `pnpm dev:staff` (:3000), `pnpm dev:web` (:3001) | development, tests | seed (synthetic) |
| Preview | Supabase project `lakshmi-dev` | preview URL per PR (Vercel/Netlify) | review on phones, owner demos | seed (synthetic) |
| Production | Supabase project `lakshmi-prod` (paid plan, backups) | `staff.<domain>`, `www.<domain>` [D23] | live | real |

Hosting note [D22]: Vercel's free Hobby plan is for non-commercial use, so production uses Vercel
Pro or Netlify. Supabase's free plan pauses after 7 days without activity and has no automatic
backups; production uses Supabase Pro. Development can start on free tiers.

## Seeing the output at each step

| What | Where |
|---|---|
| Local app on your phone | `pnpm dev:staff -- -H 0.0.0.0`, open `http://<laptop-LAN-IP>:3000` on the same Wi-Fi (install needs HTTPS: use the preview URL for install tests) |
| Every PR | preview URLs posted on the PR by the host; open on Android + iPhone and install |
| Database | Supabase dashboard of `lakshmi-dev` (tables, auth users, storage) |
| Designs | Figma prototype link in `docs/DESIGN.md` |
| Errors | Sentry project |
| Test reports | Playwright HTML report as a CI artifact |

For the owner: send the preview link with three lines on what to try.

## Environment variables (names only; values in the host, never in git)

| Variable | Used by | Purpose |
|---|---|---|
| `DATABASE_URL` | api | pooled Postgres connection (transaction mode) |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | apps | Auth client |
| `SUPABASE_SERVICE_ROLE_KEY` | api | signed upload URLs, admin user invites |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | api, staff | Web Push |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | web | spam protection |
| `CRON_SECRET` | api | weekly export job |
| `APP_ENV` | all | `local` / `preview` / `production` |
| `SENTRY_DSN` | all | errors (optional) |

## Release

1. Merge to `main` only after the test-before-merge gate (agent check + developer test of the preview build on both phones + evidence in `PROGRESS.md`) → production deploy (from step 7 on).
2. Migrations: run against `lakshmi-dev` in the PR; against production only after backup, with the
   lead's go-ahead, then deploy.
3. Tag `v0.<step>.0`; note it in `PROGRESS.md`.
4. Rollback: redeploy the previous build; database rollback per the migration's notes.
