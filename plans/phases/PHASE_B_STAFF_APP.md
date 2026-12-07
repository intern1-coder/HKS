# Phase B: Staff app (PWA), UX and client-side outputs

Owner: devvvv (GitHub `intern1-coder`). Reviewer: project lead. Counterpart: Phase A (backend).
Source of truth: `docs/UI_UX.md`, `docs/API.md`, `docs/PRD.md`, `docs/EXPORTS.md`,
`docs/DESIGN.md`, `docs/00-decisions.md`, `traceability.csv`. Works only in the staff-app lane.
Test cases: `tests/cases/PHASE_B_STAFF_APP.md`.

## Rules that never bend
- React + TypeScript + Vite, `vite-plugin-pwa`, Tailwind/shadcn, TanStack Query, Dexie (ADR 0005).
  No new library category without an ADR.
- Display server values (totals, numbers, times, "can approve"). A preview from `frontend/shared/preview` is
  allowed while editing or offline and is always labelled; it is never saved, printed or billed.
- No secrets in the browser; no direct database access.
- Mobile first (360 px), large tap targets, labels on every input, never colour alone.
- Screens match an approved Figma frame (`docs/DESIGN.md`); frame link in the branch report.
- No images in quotation or bill PDFs.

## Step B0: Typed client (needs A0)
Typed client generated from `docs/openapi.json` (`openapi-typescript` + `openapi-fetch`) in
`frontend/shared/api`; error wrapper for the common error shape; session cookie with
`credentials: "include"` and the `X-CSRF-Token` header; point at the mock API (`MOCK_API=true`)
until the real endpoint exists. TypeScript preview maths in `frontend/shared/preview` passing the
golden cases in `tests/fixtures/rules/`.

## Milestones

| # | Scope | Screens | Exit gate |
|---|---|---|---|
| B1 | Vite app skeleton in `frontend/staff`, routing, layout, bottom tabs/sidebar, tokens from Figma, `vite-plugin-pwa` manifest, icons, service worker, "new version" toast | — | installs on Android + iPhone (UAT); checks green |
| B2 | Login, session guard, install help card, users admin | S1, S2, S18 | keyboard and a11y checks; role-based menu |
| B3 | Catalog browsing, search, full-screen gallery, admin catalog with image upload | S4–S6, S17 | e2e: add product with image → visible in catalog |
| B4 | Quotation editor with unit-aware quantity input, add-item sheet, review/confirm, quotation PDF download + share (server PDF, kept on device for offline re-share), list with filters and expiry badge, detail with timeline and activity log, edit and approve | S7–S11 | e2e: create → review → confirm → PDF → edit → approve; amounts equal server values |
| B5 | Bills tab and list, Make bill on approved quotations, New bill (direct, D47), bill editor (add, remove, change lines; kg.gm weights; D49), bill confirmation, issue, bill PDF download + share, bill cancel (owner) | S12–S14 | e2e: approve → make bill → change lines → weigh → issue → PDF; Make bill absent when not approved |
| B6 | Home dashboard, settings, enquiries inbox with convert, customers, push opt-in | S3, S15, S16, S19 | e2e: enquiry → convert → draft quotation |
| B7 | Connection monitor + status chip, offline mode (cache, outbox, provisional number), sync, conflict screen | S20 | e2e in Playwright offline mode; UAT in airplane mode on both phones |
| B8 | Reports screen (owner and accountant): presets, custom range, Summary / Items / Bills tabs, PDF and Excel download | S21 | e2e: owner downloads both formats; sales and office never see Reports |

## Definition of done per milestone
Cases written first and all Pass; UAT items ticked on both phones; commands and results in
`PROGRESS.md`; FR IDs in `traceability.csv`; screenshots at 390 px in the branch report; one branch (no pull request):
`staff/<milestone>-<slice>`.

## Hand-offs to Phase A
Missing or awkward endpoint or field → raise it against `docs/API.md` in the branch report; never work around
it with browser-side money logic or direct database calls.
