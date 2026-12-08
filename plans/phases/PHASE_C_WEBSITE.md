# Phase C: Marketing website

Owner: devvvv (GitHub `intern1-coder`). Reviewer: project lead; content approved by the owner.
Source of truth: `docs/UI_UX.md` (W1–W8), `docs/PRD.md` FR-100–108, `docs/DESIGN.md`,
`docs/PRODUCT_CATALOG.md`. Works only in the website lane. Starts after step 8 of
`plans/IMPLEMENTATION.md`. Test cases: `tests/cases/PHASE_C_WEBSITE.md`.

## Rules that never bend
- Never show prices, rates or customer data.
- Products come from the shared catalog (published only); never a second product list.
- Every enquiry goes through `POST /api/public/enquiries` (built in A7).
- Marwadi touch stays subtle and is approved in Figma before code.
- Lighthouse mobile 90+ for performance, accessibility, SEO.

## Milestones

| # | Scope | Pages | Exit gate |
|---|---|---|---|
| C1 | Designs in Stitch → Figma for all pages, mobile + desktop; owner approval | W1–W8 | frames marked "Ready for dev" |
| C2 | Vite + React site in `frontend/web` with build-time pre-rendering (D32), header/footer, Marwadi accent components, home page | W1 | built HTML contains the page text without JavaScript; local build reviewed on phones over Wi-Fi |
| C3 | Products, category and product pages pre-rendered from `GET /api/public/catalog`; rebuilt by the `rebuild_website` hook when the catalog changes | W2–W4 | unpublished product not visible; no prices in HTML |
| C4 | Contact / request-a-quote form with Turnstile; privacy page | W7, W8 | e2e: form → enquiry appears in staff inbox (staging) |
| C5 | Content: About, Indian steel industry, SS grades, HPL guide (MDX), approved by owner | W5, W6 | owner sign-off recorded in `PROGRESS.md` |
| C6 | SEO (metadata, sitemap, Open Graph, structured data), analytics, domain, launch | all | Lighthouse 90+; live on domain |

## Definition of done per milestone
Cases Pass; screenshots at 390 px and 1440 px in the branch report; `PROGRESS.md` and `traceability.csv`
updated; one branch `web/<milestone>-<slice>` (no pull request).
