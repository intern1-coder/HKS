# ADR 0005: Team stack (React + Vite, FastAPI, PostgreSQL, S3, Procrastinate, Docker Compose)

Status: Accepted (2026-12-07, devvvv). **Supersedes ADR 0002.**

## Context
The developer works on another project with the same team using React + Vite, FastAPI,
PostgreSQL, SQLAlchemy/Alembic, S3-compatible storage (MinIO locally), Procrastinate and Docker
Compose. Using the same stack here means one set of skills, tools and habits, and team members
can help or take over without learning a second stack. (That project's AI extraction part is not
needed here.)

## Decision

| Layer | Choice |
|---|---|
| Staff app | React + TypeScript, built with Vite; installable PWA via `vite-plugin-pwa` (Workbox service worker, web manifest) |
| Website | React + TypeScript + Vite, public pages **pre-rendered at build time** (see "Website and search engines") |
| UI | Tailwind CSS + shadcn/ui (Radix), shared in `frontend/shared` |
| Front-end data | TanStack Query, React Hook Form + Zod, typed API client generated from `docs/openapi.json` (`openapi-typescript` + `openapi-fetch`) |
| Offline store | Dexie (IndexedDB) for the outbox and cached quotations (ADR 0004) |
| PDFs | Generated on the server in Python with **WeasyPrint** (Jinja2 HTML + CSS templates matched to the owner's formats); ReportLab as fallback if a layout cannot be done in HTML/CSS. No paid PDF API. Offline: a print-ready HTML view marked "Provisional" (browser print/share) |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, pydantic-settings |
| Database | PostgreSQL 16, SQLAlchemy 2.x (async, asyncpg), Alembic migrations |
| Files | S3-compatible object storage via boto3; MinIO locally; production provider open (D33) |
| Background jobs | Procrastinate (queue stored in PostgreSQL): 15-day purge, weekly export, push notifications |
| Auth | Email + password (Argon2), server-side sessions in an HTTP-only cookie, CSRF token |
| Push | Web Push via `pywebpush` from a Procrastinate task |
| Local dev | Docker Compose: PostgreSQL 16, MinIO, API, worker |
| Packages | `uv` (Python, `uv.lock`), npm workspaces (frontend, `package-lock.json`) |
| Quality | Ruff + mypy, ESLint + Prettier, pytest, Vitest + Testing Library, Playwright |

## What changes from ADR 0002
- Next.js → Vite + React (two front ends: `frontend/staff`, `frontend/web`).
- Supabase (Postgres, Auth, Storage, pg_cron) → own PostgreSQL 16, FastAPI auth, S3/MinIO,
  Procrastinate.
- Drizzle / TypeScript backend → FastAPI + SQLAlchemy + Alembic.
- `packages/contracts` (Zod) → FastAPI's OpenAPI schema committed as `docs/openapi.json`; the
  frontend generates its typed client from it.
- Business rules move from `packages/core` (TypeScript) to `backend/app/domain` (Python). The
  frontend's labelled preview (editing and offline) uses a small TypeScript copy in
  `frontend/shared/preview`, and **both are tested against the same golden cases** in
  `tests/fixtures/rules/*.json`, so they cannot drift apart silently.

Unchanged: PWA (ADR 0001), integer paise and grams (ADR 0003), online-first with offline fallback
(ADR 0004), all requirements and business rules.

## PDFs (decided 2026-12-07)
No paid PDF API: quotations and bills hold customer data and a free, self-hosted library does the
job. The API renders PDFs with **WeasyPrint** from Jinja2 HTML + CSS templates in
`backend/app/templates/pdf/` (A4, `@page` rules, Noto fonts for ₹ and Indian scripts). One
template per document, so changing a format (D30, D31) touches one file. ReportLab is the
fallback for any layout HTML/CSS cannot do. Bill PDFs are rendered once from the frozen snapshot
and stored in the private S3 bucket. Offline, the staff app shows the same layout as a print-ready
HTML page marked "Provisional" (it can be printed or shared); the real PDF is made after sync.

The API image needs WeasyPrint's system libraries (Debian/Ubuntu base):
`libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 libfontconfig1
shared-mime-info fonts-noto-core fonts-noto-ui-core` (plus `fonts-noto-extra` if Kannada or
Hindi text is printed). Checked in CI by rendering a sample PDF inside the built image.

## Website and search engines (open question D32)
A plain Vite single-page app sends an empty page to search engines until JavaScript runs, which is
weak for SEO. Two options:
1. **Recommended:** keep `frontend/web` on Vite + React and **pre-render every public page to
   static HTML at build time** (e.g. `vite-react-ssg`), rebuilt when the catalog changes (webhook
   from the API or nightly). Same stack, fast pages, good SEO.
2. A separate light static site generator for the website only (e.g. Astro). Also good for SEO but
   adds a second tool.

Until the user decides, plan for option 1.

## Consequences
- Production runs Docker containers (API, worker) next to PostgreSQL and S3; static front ends
  are served from a CDN or the same server (D33).
- PR preview URLs exist for the front ends; they talk to a shared staging API (or the mock API).
- Two copies of the preview maths (Python authoritative, TypeScript preview) need the shared
  golden tests; the server value always wins.
