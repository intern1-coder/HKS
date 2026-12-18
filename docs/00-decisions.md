# 00 Decision register

Every business or technical question gets an ID here. **Open** items are never guessed in code:
build the **safe default** written in the table, keep it configurable where possible, and
mention the ID in the branch report. When a decision is made, change the status to **Accepted**, record
who decided and when, and update every doc it touches on the same branch.

Status: **Accepted** (decided) · **Open** (default in use) · **Waiting** (needs an input file) ·
**Deferred** (deployment phase, D54; not needed during development).

## Accepted

| ID | Decision | Decided by |
|---|---|---|
| D01 | Staff app is an installable **PWA**, not Flutter or React Native: iPhones cannot install apps outside the App Store. One codebase for Android, iPhone and desktop. See ADR 0001. | devvvv, 2026-12-07 |
| D02 | Stack follows the team's other project: React + TypeScript + Vite (PWA), FastAPI, PostgreSQL 16 + SQLAlchemy + Alembic, S3 (SeaweedFS locally, ADR 0008; MinIO was dropped, D53), Procrastinate, Docker Compose, `uv` + npm. See ADR 0005 (supersedes ADR 0002). | devvvv, 2026-12-07 |
| D03 | Build order: backend + staff app first, marketing website last. | devvvv, 2026-12-07 |
| D04 | Money as integer paise, weight as integer grams. See ADR 0003. | devvvv, 2026-12-07 |
| D05 | **Online-first.** Offline mode only when the device's connection is lost or very weak; drafts queue on the device and sync later. The device measures its own connection. See ADR 0004. | devvvv, 2026-12-07 |
| D06 | Approved quotations can be turned into a **bill** (separate PDF format) after a confirmation step that checks items, quantities and weights. | devvvv, 2026-12-07 |
| D07 | Stock is **not** tracked in this system (a separate stock app exists). | devvvv, 2026-12-07 |
| D08 | Unapproved quotations are deleted automatically after 15 days. Quotations and bills never carry images. | devvvv, 2026-12-07 |
| D11 | Quotation rates **include all taxes**. Quotations show **no GST** of any kind: no GST lines, no tax percentages, no GSTIN. | devvvv, 2026-12-07 |
| D12 | The bill is an **internal bill**, not a GST tax invoice. No GST lines, tax percentages, GSTIN or HSN codes. Any tax invoice is made outside this system. | devvvv, 2026-12-07 |
| D13 | Bills use our **own number series** `LE/B/<NNNN>` (`LE/B/0001`): one series for quotation bills and direct bills, **never resets**, four digits growing to five after 9999. Replaces the form `LE/INV/<YYYY>/<NNN>` of the invoice template (recorded 2026-12-07). One active bill per quotation. | owner side, 2026-12-11 |
| D17 | **Each person has their own login** (email + password created by the owner) with one role that decides what they can do. No shared logins, no phone OTP. | devvvv, 2026-12-07 |
| D35 | **Two steps: confirm, then approve.** (1) Confirm: the salesperson adds the customer's items and taps **Done**; a confirmation screen shows the quotation to the customer; after the customer agrees, **Done** again saves it as confirmed with its number and the PDF is printed or shared. (2) Approve: if the customer comes back within 15 days, staff find the quotation by number in the Quotations section and tap the **tick**; it turns **green** (approved by the customer) and the approval date is recorded next to the quotation date. Approved quotations go straight to billing (D48, D49). Quotations not approved within 15 days are deleted. Any staff login that can create quotations (sales, office, owner) can approve; no owner permission needed. | devvvv, 2026-12-07 |
| D30 | **Quotation PDF format** received: one-page and two-page templates in `docs/pdf/quotation/`; layout written down in its README and `EXPORTS.md` §1. | devvvv, 2026-12-07 |
| D34 | **PDFs rendered on the server** from HTML/CSS templates with WeasyPrint; no paid PDF API. Page count follows the number of lines automatically. See ADR 0007. | devvvv, 2026-12-07 |
| D36 | Quotation number: any format starting with `LE` is fine; we use the template's `LE/QTN/<YYYY>/<NNN>` (calendar year, resets 1 January, 3 digits growing to 4 after 999). Replaces D14. | devvvv, 2026-12-07 |
| D37 | Pipes and rods show **kg only** on the PDF (Qty = estimated kg, then weighed kg.gm); no count of lengths. Size / length shows size and length option (e.g. `1 in OD x 1.2 mm / 20 ft`). | devvvv, 2026-12-07 |
| D39 | PDF text style follows the **one-page template**: CAPITAL headings and short item names (`SS Pipe`, `SS Rod`, `SS Sheet`). | devvvv, 2026-12-07 |
| D40 | The footer icons (phone, map pin, mail) stay; they are vector drawings, not pictures, so the no-images rule holds. | devvvv, 2026-12-07 |
| D42 | Multi-page quotations show **"Page 1 of 2"**: small white text, right-aligned in the charcoal band at the bottom of every page. Single-page quotations show none. | devvvv, 2026-12-07 |
| D43 | Quotation and bill headers show **only the company name "Lakshmi Enterprises"**: no tagline or sub-title on any PDF. | devvvv, 2026-12-07 |
| D31 | **Bill (invoice) PDF format** received: one-page and two-page templates in `docs/pdf/bill/`; layout in its README and `EXPORTS.md` §3. Titled INVOICE but internal, no GST (D12). | devvvv, 2026-12-07 |
| D45 | Bill footer: the contact details (phone, address, email) appear on **every page**; the last page also has "Thank You!". | devvvv, 2026-12-07 |
| D46 | Bills made from a quotation show **"Quotation No."** under the Invoice Date; direct bills leave that line out. | devvvv, 2026-12-07 |
| D47 | **Direct bill**: a walk-in customer who wants no quotation gets a bill straight away. Staff tap "New bill", enter customer and items with weights, pass the same bill confirmation (items-checked tick), and issue the bill. No quotation number, no confirm or approve step, no quotation PDF. Same bill number series and PDF. | devvvv, 2026-12-07 |
| D48 | **No delivery to-do and no `delivered` status.** The sale ends when the bill is issued, for quotations and direct bills alike. Approved quotations go straight to billing. No loading slip. | devvvv, 2026-12-07 |
| D49 | **Bill drafts are editable.** When the customer returns, staff take out the items and make the bill from what is actually taken: "Make bill" copies the approved quotation's lines into a bill draft where items, quantities, rates and weights can be added, removed or changed. The quotation itself stays unchanged. | devvvv, 2026-12-07 |
| D50 | **Owner reports**: weekly and monthly statistics, item quantities and bill lists, downloadable as landscape PDF or Excel. **Owner and accountants** can see and export them (D51). | devvvv, 2026-12-07 |
| D51 | Accountants can also see and export the reports; sales and office cannot. | devvvv, 2026-12-07 |
| D52 | Quotation note wording: "Pipe and rod amounts are final after weighing (kg.gm) when the bill is made. Rates are valid for 15 days." Replaces the sample's "at delivery" (no delivery step, D48); a final-PDF fix like D42 and D43. | devvvv, 2026-12-07 |
| D29 | Screens are designed in **Google Stitch** and finished in **Figma** (`docs/DESIGN.md`). | devvvv, 2026-12-07 |
| D53 | **SeaweedFS** is the S3-compatible server in local Docker Compose and CI (ADR 0008). MinIO stopped publishing Docker images (October 2025) and its repository was archived (April 2026). App code stays plain S3 through boto3, so the hosted storage provider (deployment phase, D33) is unaffected. | devvvv, 2026-12-08 |
| D54 | **Development phase is local only.** All development and testing run on the developer's machine (Docker Compose stack, `npm run dev`, the automated tests) and in CI. Nothing about hosting, branch previews or deployment is set up, tested or required now. Hosting is chosen, set up and tested on the real hosts in a later **deployment phase** (see "Deferred to deployment phase" below). Host names in the docs (Vercel, Render, Supabase and others) are **examples, not decisions**. | devvvv, 2026-12-08 |
| D56 | **Editing the catalog is open to every signed-in user** (owner, sales, office, accountant): categories, products and sizes, including rates. Each changed row is marked `edited` with time and user. Creating and deleting stay `catalog.edit`. | owner, 2026-12-09 |
| D57 | **No product images.** Image upload, storage, tables and API are removed from the catalog; the gallery in the app and website is dropped until the owner asks again. | owner, 2026-12-09 |
| D41 | **An approved quotation that was edited prints "(Edited)" after its number** on the PDF, never "Rev N". The `revision` count is still stored and returned by the API. | owner, 2026-12-08 |
| D60 | **Auto-delete days and what the PDFs print.** (1) The 15-day delete is the default, and the owner can change `auto_delete_days` in Settings, from 1 to 365. The nightly purge, the "expires in N days" count and the dashboard "expiring soon" count all use the saved number. It has no effect on the PDFs (they still say rates are valid for 15 days). (2) The company details (name, address, phone, email) stay fixed, as in the owner's reference PDFs (D59). Settings only holds an on/off switch for each of the four (`show_company_name`, `show_address`, `show_phone`, `show_email`), and the quotation and bill PDFs leave out a detail that is switched off. A bill keeps the switches it was issued with. GST is not part of this. | owner, 2026-12-18 |

## Open (owner to answer; default is what we build)

| ID | Question | Safe default built until answered | Affects |
|---|---|---|---|
| D10 | How are pipes and rods priced: rate per kg × weighed kg, or rate per length? Is the quotation total an estimate until weighed? | Rate per kg; optional estimated weight at quotation; actual kg.gm entered in the bill sets the final amount | BUSINESS_RULES §2 |
| D15 | After approval, who may edit? Does a changed approved quotation need re-approval? | Sales/office/owner may edit; it becomes a new revision, stays approved, change logged | BUSINESS_RULES §4 |
| D16 | Which roles exist and what each may do. May accountants edit anything? (Approval is open to sales, office and owner, D35.) | Roles owner, sales, office, accountant; accountants read-only, except editing the catalog (D56) | SECURITY §roles |
| D19 | 15-day deletion counted from creation or from last edit? Do cancelled ones go too? Keep a trash bin? | From creation; draft, confirmed and cancelled deleted; no trash | BUSINESS_RULES §6 |
| D20 | Which customer fields beyond name, phone, town? | Optional address (no GSTIN, D11) | DATABASE §customers |
| D21 | Website languages | English first; Kannada/Hindi later | Phase C |
| D24 | Confirm product list, sizes, grades | Taxonomy in PRODUCT_CATALOG as draft | A3, B3 |
| D25 | Logo and brand colours: existing or new? | New simple wordmark designed in Figma | DESIGN |
| D26 | Number of staff devices, Android vs iPhone, iOS versions (iPhone needs iOS 16.4+ for notifications) | Mixed fleet | TESTING |
| D32 | Website rendering: pre-render the Vite site's public pages at build time (recommended), or a separate light static site (e.g. Astro)? A plain Vite single-page app is weak for search engines. | Pre-render at build time (ADR 0005) | Phase C |
| D38 | Units and item list: the developer will supply the exact item list and units; the template's items and units (including `ft`) are placeholders | Units pcs, sheets, kg as planned; no `ft` until the list arrives. Until then the seed uses the **DUMMY** catalog `backend/scripts/data/sample_catalog.json` (made-up example data, not the shop's items or prices) | BUSINESS_RULES §2, PRODUCT_CATALOG |
| D27 | Office contact numbers, address and terms printed on quotations and bills | Owner provides; editable in Settings | settings |
| D58 | Should confirmed or approved quotations be locked against edits? | Locked by default, with a lock and unlock action on each quotation for users who may edit quotations, every change logged (asked 2026-12-10). `QUOTATION_EDIT_LOCK` is only the default of new quotations | BUSINESS_RULES §4, API |
| D62 | **Added items and the star.** The owner's "Add new item" goes straight into the catalogue; an item added by sales or office stays only on its quotation or bill as `pending` and prints a ★ with a note on the PDF until the owner approves it, when it joins the catalogue and the star goes. Manual free-text lines follow the same rule. Same for quotations and bills. | Built as written (BUSINESS_RULES 5a, API.md): added items go to a catalogue category "New items", not published on the website. The owner may want another category or a review screen. The approval is not logged as an event yet. | docs/BUSINESS_RULES.md 5a, `backend/app/routes/quotation_api.py` |
| D61 | **PDF rules, by the developer's instruction (2026-12-18/19); the owner is to confirm.** Quotation and bill: page 1 holds 12 items; page 2 and later hold up to 16 (`ROWS_ON_LATER_PAGES`, tunable from 16 to 18 in `backend/app/pdf/layout.py`); every page, a single page too, says "Page X of N"; the totals, amount in words, "Thank You!" and Terms & Conditions (quotation) are on the last page only, so the quotation also prints the amount in words and "Thank You!" now; the bill is labelled "BILL" (bill and invoice are one thing; file `Bill-LE-B-0001.pdf`); the owner's logo prints on both. | **Built as written.** Differs from the owner's references: the bill had 18 rows on page 1 and no number on one page; a one-page quotation now holds 6 lines, not 7, because of the amount in words. The logo is the owner's file (`docs/Lakshmi Enterprises Logo.png`, copy in `backend/app/pdf/assets/logo.png`); it is a picture, so the no-images rule (D40) is relaxed for this one file. | `backend/app/pdf/layout.py`, docs/EXPORTS.md, docs/pdf/*/README.md |
| D59 | **The quotation PDF follows the owner's two reference PDFs exactly** (one page, and two pages or more): their contact details, note and three terms; no "Estimate" wording and no discount or round-off rows on the PDF; `rft` is printed `ft`; the customer block and Quoted By are on every page. The tagline stays removed (D43). Replaces, for the quotation PDF only, the D52 note wording, the dropped delivery term, the D27 placeholders and the estimate mark of BUSINESS_RULES §2. Stored data is unchanged. | owner, 2026-12-10 |
| D55 | Precision of millimetre sizes: `docs/DATABASE.md` says integer mm, but the dummy catalog has 1.2 mm sheets and 19.05 mm pipes. | The API sends `size_mm` and `thickness_mm` as decimal strings with at most 2 decimals; A3 built `numeric(7,2)` (up to 99999.99). | DATABASE §product_variants, API |

## Deferred to deployment phase

Not open questions for development: none of these blocks a milestone, and nothing here is set up
or tested until the deployment phase (D54). Host names are examples, not decisions.

| ID | Question | Current plan (example only, confirmed in the deployment phase) | Affects |
|---|---|---|---|
| D28 | Where do the two front ends run? | The app has exactly two front ends, `frontend/staff` and `frontend/web`. Plan: each becomes its own Vercel project in the client's own Vercel account (the developer said on 2026-12-07 to use Vercel; on 2026-12-08 that Vercel is an example until the client's account exists). Branch previews are not used during development. ADR 0006. | DEPLOYMENT |
| D33 | Where do the API, worker and PostgreSQL run, and which S3 provider holds exports? Vercel cannot run the worker or PostgreSQL. | Examples: one small server in an Indian region with Docker Compose (ADR 0006), or managed hosts such as Render (API, worker) and Supabase (PostgreSQL, storage). Front ends would rewrite `/api/*` to it. | DEPLOYMENT |
| D22 | Monthly hosting budget (front-end host plan, API + worker + PostgreSQL host, object storage, backups) | Local Docker during development; paid hosting chosen in the deployment phase, before go-live | DEPLOYMENT |
| D23 | Domain name and who owns it | Buy in the deployment phase, before go-live | DEPLOYMENT |

## Waiting for input files

| ID | Needed | Placeholder in use | Where to put it |
|---|---|---|---|
