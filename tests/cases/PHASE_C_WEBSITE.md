# Test cases: Phase C (website)

Format and rules: `tests/README.md`. E2E at 390×844 and 1440×900. All start as `Not run`.

| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| C1-01 | FR-106 | manual | Figma frames W1–W8 mobile + desktop | marked Ready for dev; owner approval noted in PROGRESS.md | Not run | |
| C2-01 | FR-100 | e2e | Home | hero, categories, why us, request-a-quote button, map | Not run | |
| C2-02 | FR-104 | e2e | WhatsApp button | opens `https://wa.me/91…` | Not run | |
| C3-01 | FR-101 | e2e | Products → category → product | images, grades, sizes, uses | Not run | |
| C3-02 | FR-14 | e2e | Search page HTML for "₹" and rate fields on all product pages | none found | Not run | |
| C3-03 | FR-14 | e2e | Unpublished product URL | 404 | Not run | |
| C3-04 | FR-101 | e2e | Publish a product in staff app (staging) | `rebuild_website` hook fires; product appears after the rebuild | Not run | |
| C3-05 | FR-108 | e2e | Fetch each page with JavaScript disabled | full page text and title present in the HTML (pre-rendered) | Not run | |
| C4-01 | FR-105 | e2e | Submit form with valid data (Turnstile test key) | thank-you message; enquiry in staff inbox (staging) | Not run | |
| C4-02 | FR-105 | e2e | Missing phone / invalid phone | inline errors; nothing sent | Not run | |
| C4-03 | FR-105 | e2e | "Request a quote for this" on a product | form pre-filled with that product | Not run | |
| C5-01 | FR-102/103 | manual | About and guide pages | owner approves text; recorded in PROGRESS.md | Not run | |
| C6-01 | FR-108 | e2e | Every page | unique title + description; sitemap lists all pages | Not run | |
| C6-02 | NFR-09 | manual | Lighthouse mobile on Home, Category, Product, Contact | ≥ 90 performance, accessibility, SEO | Not run | |
| C6-03 | — | e2e | axe on every page | no serious violations | Not run | |
