# Architecture

Stack decision: ADR 0005 (team stack). PWA: ADR 0001. Money: ADR 0003. Offline: ADR 0004.

## 1. Overview

```
 Customers (browser)                                 Staff, owner, office, accountants
        │                                            (Android / iPhone PWA, desktop)
        ▼                                                          ▼
 ┌───────────────────────────┐                  ┌───────────────────────────────┐
 │ frontend/web              │                  │ frontend/staff                │
 │ React + Vite, pages       │                  │ React + Vite PWA              │
 │ pre-rendered at build     │                  │ (vite-plugin-pwa, Dexie)      │
 └────────────┬──────────────┘                  └───────────────┬───────────────┘
              │ POST /api/public/enquiries                      │ /api/* (session cookie + CSRF)
              │ GET  /api/public/catalog (build time)           │
              ▼                                                 ▼
 ┌───────────────────────────────────────────────────────────────────────────────┐
 │ backend/  FastAPI (Python 3.12+)                                               │
 │   api/      routes: one permission per route, Pydantic validation             │
 │   domain/   pure business rules (money, units, statuses, bills, expiry)       │
 │   services/ transactions, numbering, audit events                             │
 │   models/   SQLAlchemy 2.x · alembic/ migrations                              │
 │   adapters/ S3 (boto3), web push, Turnstile                                   │
 │   workers/  Procrastinate tasks: 15-day purge, weekly export, push            │
 └───────────────┬───────────────────────────────┬───────────────────────────────┘
                 ▼                               ▼
        PostgreSQL 16 (data + job queue)   S3-compatible storage (MinIO locally):
                                           product images, export files
```

- The browser never talks to the database; only to `/api/*`.
- **The server is authoritative** for totals, numbers, timestamps, status changes and
  permissions. The UI displays what the API returns (plus a labelled preview while editing or
  offline).
- One catalog, one database, two front ends.

## 2. Folders and lanes

| Path | Lane | Contains |
|---|---|---|
| `backend/app/api` | A (backend) | FastAPI routers, dependencies (auth, permission, CSRF) |
| `backend/app/domain` | A | Pure rules: units, money, kg.gm, totals, status transitions, expiry, bill eligibility. No I/O |
| `backend/app/models`, `backend/alembic` | A | SQLAlchemy models, Alembic migrations |
| `backend/app/services` | A | Use cases in transactions, numbering, audit events |
| `backend/app/adapters` | A | S3 storage, web push, Turnstile, PDF rendering (WeasyPrint) |
| `backend/app/templates/pdf` | A | Jinja2 HTML + CSS templates: quotation, loading slip, bill |
| `backend/app/workers` | A | Procrastinate tasks and periodic schedules |
| `infra/` | A | `docker-compose.yml` (PostgreSQL 16, MinIO, API, worker), Dockerfiles |
| `docs/openapi.json` | A | Generated from FastAPI, committed; the contract for the front ends |
| `frontend/staff` | B (staff app) | Screens, PWA, offline outbox, download/share of server PDFs, offline print view |
| `frontend/shared` | B | UI components, design tokens, generated API client, preview maths, connection monitor |
| `frontend/web` | C (website) | Marketing pages, MDX content, pre-rendering |

Rules for who edits what: `.claude/rules/git-workflow.md`.

**Contract first (milestone A0):** FastAPI app with every endpoint in `docs/API.md` stubbed behind
`MOCK_API=true` returning realistic synthetic data and the common error shape; `docs/openapi.json`
exported from it. The staff app is built against this mock before the real backend exists.

**One rule set, two languages:** the authoritative rules are Python (`backend/app/domain`). The
staff app's preview (live totals while typing, offline drafts) uses a TypeScript copy in
`frontend/shared/preview`. Both run the same golden cases in `tests/fixtures/rules/*.json` in CI.

## 3. Key decision: installable PWA (ADR 0001)

Apps must run on Android and iPhone **without** the Play Store or App Store.

| Option | Android without store | iPhone without store | Verdict |
|---|---|---|---|
| Flutter | Yes (APK) | No practical way: App Store, TestFlight (still App Store Connect, builds expire in 90 days), Ad Hoc (paid developer account, each phone registered, max 100) or Enterprise (not available to a small proprietorship) | Rejected |
| React Native (Expo) | Yes (APK) | Same Apple limits | Rejected |
| **PWA** | Yes, Chrome "Install app" | Yes, Safari "Add to Home Screen" (push on iOS 16.4+) | **Chosen** |

One codebase for Android, iPhone and desktop. Updates reach everyone on the next open. If store
apps are wanted later, wrap the same PWA with Capacitor; an Android APK can also be produced from
the same PWA with Bubblewrap (Trusted Web Activity). No rewrite either way.

Accepted trade-offs: no Bluetooth printer on iPhone (print through the share sheet or desktop),
iPhone installs from Safari only, iOS may clear caches after weeks of no use (data is on the server).

### 3.1 How staff install the app

One link for everyone (e.g. `https://staff.<domain>`).

**Android (Chrome):** open the link → tap **Install app** (or ⋮ → Add to Home screen) → open the
Lakshmi icon.

**iPhone (Safari, iOS 16.4+):** open the link in **Safari** → **Share** → **Add to Home Screen** →
**Add** → always open from the icon (needed for notifications). iPhone shows no automatic prompt,
so the app shows a "How to install" card in Safari until installed.

**Desktop:** Chrome/Edge install icon in the address bar, or use it in a tab.

A printed one-page install card with screenshots goes to the office at go-live.

## 4. Online-first with an offline fallback (ADR 0004)

Normal use is online. Offline mode switches on only when **this device's** connection is lost or
too weak. The server cannot see a phone's signal, so the device measures it:

1. `navigator.onLine` and `online`/`offline` events.
2. Network Information API (`effectiveType`, `rtt`) where available: Chrome on Android yes,
   **Safari on iPhone no**, so it is only a hint.
3. A latency probe on every platform: `GET /api/health` every 30 s while open and after any
   failed request; 5 s timeout.

| State | Rule (thresholds in `frontend/shared`) | Behaviour |
|---|---|---|
| `good` | probe OK, RTT < 1.5 s | Normal |
| `weak` | RTT 1.5–5 s, or 1 of last 3 probes failed, or `effectiveType` 2g/slow-2g | Online; amber chip; writes retried with backoff; catalog cache-first |
| `offline` | no network, or 2 of last 3 probes failed | Offline mode: drafts go to a device outbox |

| Action | Offline? |
|---|---|
| Browse catalog with images | Yes (service-worker cache) |
| View recent quotations (last 50 opened + last 7 days) | Yes (IndexedDB) |
| Create a quotation / edit a draft | Yes, provisional number, synced later |
| Review screen and provisional print view (marked "Provisional", printable/shareable) | Yes |
| Confirm, approve, weights, deliver, bill, edit confirmed/approved | No (need server time and number) |

Sync: client-generated UUIDs make saves idempotent; each quotation has a `version`; a stale
version returns `409 version_conflict` and the app shows both versions for the user to choose.
Android flushes the outbox with Background Sync; iPhone flushes on next open.

## 5. Stack (ADR 0005)

| Layer | Choice |
|---|---|
| Front ends | React + TypeScript, Vite; npm workspaces in `frontend/` |
| PWA | `vite-plugin-pwa` (Workbox), web manifest; Dexie (IndexedDB) for offline |
| UI | Tailwind CSS + shadcn/ui; tokens from Figma |
| Front-end data | TanStack Query, React Hook Form + Zod, client generated from `docs/openapi.json` |
| PDFs | Generated on the server in Python with **WeasyPrint** (Jinja2 HTML + CSS templates matched to the owner's formats); ReportLab as fallback if a layout cannot be done in HTML/CSS. No paid PDF API. Offline: a print-ready HTML view marked "Provisional" (browser print/share) |
| Website rendering | Build-time pre-rendering of public pages (D32) |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, pydantic-settings; `uv` |
| Database | PostgreSQL 16, SQLAlchemy 2.x async (asyncpg), Alembic |
| Files | S3-compatible storage via boto3 (MinIO locally) |
| Jobs | Procrastinate (PostgreSQL-backed queue) with periodic tasks |
| Auth | Email + password (Argon2), server-side sessions, HTTP-only cookie, CSRF token |
| Push | Web Push (VAPID) via `pywebpush` |
| Spam protection | Cloudflare Turnstile on the website form, verified by the API |
| Local dev | Docker Compose |
| Tests | pytest, Vitest + Testing Library, Playwright |
| Quality | Ruff, mypy, ESLint, Prettier, GitHub Actions CI |
| Errors | Sentry (backend and front ends) |
| Hosting | D33: Docker containers on a small server or container host in India; static front ends on a CDN with PR previews (`plans/DEPLOYMENT.md`) |

## 6. Repository layout

```
/
├── CLAUDE.md  README.md  PROJECT_SPEC.md  PROGRESS.md  traceability.csv  .env.example
├── .claude/rules/          git-workflow, testing, lessons-learned
├── docs/                   decisions, PRD, architecture, database, API (+ openapi.json), rules, UI, exports, security, design, catalog, lessons, adr/
├── plans/                  IMPLEMENTATION, phases/, TESTING, DEPLOYMENT, GO_LIVE, ACCEPTANCE_CASES, GITHUB_WATCHER
├── backend/                app/{api,domain,models,services,adapters,workers}, alembic/, pyproject.toml, uv.lock   (A1)
├── frontend/               staff/, web/, shared/, package.json (npm workspaces)                               (B1, C2)
├── infra/                  docker-compose.yml, Dockerfiles                                                     (P0)
├── tests/                  cases/, runbook, UAT, unit/, integration/, e2e/, fixtures/
└── design/                 quotation-format/, bill-format/
```
