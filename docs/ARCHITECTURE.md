# Architecture

## 1. Overview

```
 Customers (browser)                                Staff, owner, office, accountants
        │                                           (Android / iPhone PWA, desktop)
        ▼                                                         ▼
 ┌──────────────────────┐                          ┌──────────────────────────────┐
 │ apps/web  (Next.js)  │                          │ apps/staff  (Next.js PWA)    │
 │ marketing site, SSG  │                          │ UI + admin screens           │
 │ app/api/enquiry ─────┼──┐                    ┌──┼─ app/api/*  (thin routes)    │
 └──────────────────────┘  │                    │  └──────────────────────────────┘
                           ▼                    ▼
                 ┌──────────────────────────────────────────┐
                 │ packages/api   server-side handlers       │  permission check per route,
                 │   uses packages/contracts (Zod)           │  validation, business rules
                 │   uses packages/core (pure rules)         │  (server is authoritative)
                 │   uses packages/db (Drizzle)              │
                 └──────────────────┬───────────────────────┘
                                    ▼
                 ┌──────────────────────────────────────────┐
                 │ Supabase: Postgres · Auth · Storage ·     │
                 │ pg_cron (15-day purge)                    │
                 └──────────────────────────────────────────┘
```

- The browser never talks to the database. It talks to `/api/*` routes only (plus Supabase Auth
  for sign-in and signed upload URLs for images).
- **The server is authoritative** for totals, numbers, timestamps, status changes and permissions.
  The UI displays what the API returns.
- One catalog, one database, two front ends.

## 2. Packages and lanes

| Path | Lane | Contains |
|---|---|---|
| `packages/contracts` | A (backend) | Zod schemas and TypeScript types for every request/response in `docs/API.md`; MSW mock handlers with synthetic data |
| `packages/core` | A | Pure rules: units, money, kg.gm, totals, status transitions, expiry, bill eligibility. No I/O |
| `packages/db` | A | Drizzle schema, SQL migrations, seed, query helpers |
| `packages/api` | A | Route handlers' logic: auth, permission, validation, transactions |
| `supabase/` | A | Local Supabase config, `pg_cron` job SQL |
| `apps/*/app/api/` | A | One-line route files mounting `packages/api` handlers |
| `apps/staff` | B (staff app) | Screens, PWA, offline outbox, PDFs |
| `packages/ui` | B | Shared components and design tokens |
| `apps/web` | C (website) | Marketing pages, MDX content |

Dependency direction: `apps → packages/ui, packages/contracts` (and `packages/core` for
previews); `packages/api → contracts, core, db`; `packages/core` depends on nothing.
Rules for who edits what: `.claude/rules/git-workflow.md`.

**Contract first:** `docs/API.md` → `packages/contracts` → MSW mocks are built in milestone A0,
so the staff app (Phase B) can be built and tested against mocks before the backend is finished.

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

| State | Rule (thresholds in `packages/core`) | Behaviour |
|---|---|---|
| `good` | probe OK, RTT < 1.5 s | Normal |
| `weak` | RTT 1.5–5 s, or 1 of last 3 probes failed, or `effectiveType` 2g/slow-2g | Online; amber chip; writes retried with backoff; catalog cache-first |
| `offline` | no network, or 2 of last 3 probes failed | Offline mode: drafts go to a device outbox |

| Action | Offline? |
|---|---|
| Browse catalog with images | Yes (service-worker cache) |
| View recent quotations (last 50 opened + last 7 days) | Yes (IndexedDB) |
| Create a quotation / edit a draft | Yes, provisional number, synced later |
| Review screen and provisional PDF (watermarked "Provisional") | Yes |
| Confirm, approve, weights, deliver, bill, edit confirmed/approved | No (need server time and number) |

Sync: client-generated UUIDs make saves idempotent; each quotation has a `version`; a stale
version returns `409 version_conflict` and the app shows both versions for the user to choose.
Android flushes the outbox with Background Sync; iPhone flushes on next open.

## 5. Stack (ADR 0002)

| Layer | Choice |
|---|---|
| Language | TypeScript strict, pnpm workspaces (+ Turborepo optional) |
| Apps | Next.js (App Router), React |
| PWA | Web manifest + Serwist service worker; Dexie (IndexedDB) for offline |
| UI | Tailwind CSS + shadcn/ui; tokens from Figma |
| Forms / data | React Hook Form + Zod (from `packages/contracts`), TanStack Query |
| Database | Supabase Postgres via Drizzle ORM (pooled connection, transactions) |
| Auth | Supabase Auth (email + password, D17); API verifies the JWT on every call |
| Files | Supabase Storage (`catalog` bucket, public read; uploads via signed URLs) |
| Jobs | `pg_cron` in Supabase (purge), weekly CSV export |
| PDF | `@react-pdf/renderer` in the browser (works offline) |
| Push | Web Push (VAPID) sent from `packages/api` |
| Spam protection | Cloudflare Turnstile on the website form |
| Tests | Vitest, local Supabase, Playwright, MSW |
| Hosting | Vercel or Netlify, preview URL per PR (`plans/DEPLOYMENT.md`) |
| Errors | Sentry free tier |

## 6. Repository layout

```
/
├── CLAUDE.md  README.md  PROJECT_SPEC.md  PROGRESS.md  traceability.csv  .env.example
├── .claude/rules/          git-workflow.md, testing.md
├── docs/                   decisions, PRD, architecture, database, API, rules, UI, exports, security, design, catalog, adr/
├── plans/                  IMPLEMENTATION, phases/, TESTING, DEPLOYMENT, GO_LIVE, ACCEPTANCE_CASES
├── tests/                  cases/, runbook, UAT checklist, unit/, integration/, e2e/, fixtures/
├── design/                 quotation-format/, bill-format/ (owner samples)
├── apps/staff  apps/web    (created in milestones A1/B1/C2)
├── packages/{contracts,core,db,api,ui,config}
└── supabase/
```
