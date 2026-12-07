# 00 Decision register

Every business or technical question gets an ID here. **Open** items are never guessed in code:
build the **safe default** written in the table, keep it configurable where possible, and
mention the ID in the branch report. When a decision is made, change the status to **Accepted**, record
who decided and when, and update every doc it touches on the same branch.

Status: **Accepted** (decided) · **Open** (default in use) · **Waiting** (needs an input file).

## Accepted

| ID | Decision | Decided by |
|---|---|---|
| D01 | Staff app is an installable **PWA**, not Flutter or React Native: iPhones cannot install apps outside the App Store. One codebase for Android, iPhone and desktop. See ADR 0001. | devvvv, 2026-12-07 |
| D02 | Stack follows the team's other project: React + TypeScript + Vite (PWA), FastAPI, PostgreSQL 16 + SQLAlchemy + Alembic, S3 (MinIO locally), Procrastinate, Docker Compose, `uv` + npm. See ADR 0005 (supersedes ADR 0002). | devvvv, 2026-12-07 |
| D03 | Build order: backend + staff app first, marketing website last. | devvvv, 2026-12-07 |
| D04 | Money as integer paise, weight as integer grams. See ADR 0003. | devvvv, 2026-12-07 |
| D05 | **Online-first.** Offline mode only when the device's connection is lost or very weak; drafts queue on the device and sync later. The device measures its own connection. See ADR 0004. | devvvv, 2026-12-07 |
| D06 | Approved quotations can be turned into a **bill** (separate PDF format) after a confirmation step that checks items, quantities and weights. | devvvv, 2026-12-07 |
| D07 | Stock is **not** tracked in this system (a separate stock app exists). | devvvv, 2026-12-07 |
| D08 | Unapproved quotations are deleted automatically after 15 days. Quotations and bills never carry images. | devvvv, 2026-12-07 |
| D11 | Quotation rates **include all taxes**. Quotations show **no GST** of any kind: no GST lines, no tax percentages, no GSTIN. | devvvv, 2026-12-07 |
| D12 | The bill is an **internal bill**, not a GST tax invoice. No GST lines, tax percentages, GSTIN or HSN codes. Any tax invoice is made outside this system. | devvvv, 2026-12-07 |
| D13 | Bills use our **own simple number series** `LE/B/0001`, `LE/B/0002`, … that never resets. One active bill per quotation. | devvvv, 2026-12-07 |
| D17 | **Each person has their own login** (email + password created by the owner) with one role that decides what they can do. No shared logins, no phone OTP. | devvvv, 2026-12-07 |
| D28 | Front ends (`frontend/staff`, `frontend/web`) hosted on **Vercel** with a preview for every pushed branch. Backend host stays open (D33). See ADR 0006. | devvvv, 2026-12-07 |
| D35 | **Two steps: confirm, then approve.** (1) Confirm: the salesperson adds the customer's items and taps **Done**; a confirmation screen shows the quotation to the customer; after the customer agrees, **Done** again saves it as confirmed with its number and the PDF is printed or shared. (2) Approve: if the customer comes back within 15 days, staff find the quotation by number in the Quotations section and tap the **tick**; it turns **green** (approved by the customer) and the approval date is recorded next to the quotation date. Approved quotations go to packing and delivery, then weights, bill confirmation and the bill. Quotations not approved within 15 days are deleted. Any staff login that can create quotations (sales, office, owner) can approve; no owner permission needed. | devvvv, 2026-12-07 |
| D30 | **Quotation PDF format** received: one-page and two-page templates in `design/quotation-format/`; layout written down in its README and `EXPORTS.md` §1. | devvvv, 2026-12-07 |
| D34 | **PDFs rendered on the server** from HTML/CSS templates with WeasyPrint; no paid PDF API. Page count follows the number of lines automatically. See ADR 0007. | devvvv, 2026-12-07 |
| D29 | Screens are designed in **Google Stitch** and finished in **Figma** (`docs/DESIGN.md`). | devvvv, 2026-12-07 |

## Open (owner to answer; default is what we build)

| ID | Question | Safe default built until answered | Affects |
|---|---|---|---|
| D10 | How are pipes and rods priced: rate per kg × weighed kg, or rate per length? Is the quotation total an estimate until weighed? | Rate per kg; optional estimated weight at quotation; actual kg.gm at delivery sets the final amount | BUSINESS_RULES §2 |
| D15 | After approval, who may edit? Does a changed approved quotation need re-approval? | Sales/office/owner may edit; it becomes a new revision, stays approved, change logged | BUSINESS_RULES §4 |
| D16 | Which roles exist and what each may do. Is a separate delivery/loading role needed? May accountants edit anything? (Approval is open to sales, office and owner, D35.) | Roles owner, sales, office, accountant; accountants read-only; loading staff use the office role | SECURITY §roles |
| D18 | Are deliveries ever split across days or vehicles? | Not in v1; whole quotation at once | A5 |
| D19 | 15-day deletion counted from creation or from last edit? Do cancelled ones go too? Keep a trash bin? | From creation; draft, confirmed and cancelled deleted; no trash | BUSINESS_RULES §6 |
| D20 | Which customer fields beyond name, phone, town? | Optional address (no GSTIN, D11) | DATABASE §customers |
| D21 | Website languages | English first; Kannada/Hindi later | Phase C |
| D22 | Monthly hosting budget (Vercel plan, small server for API + worker + PostgreSQL, object storage, backups) | Local Docker during development; paid hosting before go-live | DEPLOYMENT |
| D23 | Domain name and who owns it | Buy before step 7 (go-live) | DEPLOYMENT |
| D24 | Confirm product list, sizes, grades; who takes product photos | Taxonomy in PRODUCT_CATALOG as draft | A3, B3 |
| D25 | Logo and brand colours: existing or new? | New simple wordmark designed in Figma | DESIGN |
| D26 | Number of staff devices, Android vs iPhone, iOS versions (iPhone needs iOS 16.4+ for notifications) | Mixed fleet | TESTING |
| D32 | Website rendering: pre-render the Vite site's public pages at build time (recommended), or a separate light static site (e.g. Astro)? A plain Vite single-page app is weak for search engines. | Pre-render at build time (ADR 0005) | Phase C |
| D33 | Backend hosting: front ends are on Vercel (D28), but Vercel cannot run the API's worker or PostgreSQL. Where do the API, worker and PostgreSQL run, and which S3 provider holds images? | One small server in an Indian region with Docker Compose (ADR 0006, recommended); Vercel rewrites `/api/*` to it | DEPLOYMENT, step 7 |
| D36 | Quotation number: the template shows `LE/QTN/2026/001`. Use that (calendar year, resets 1 January, 3 digits growing to 4 when needed), or a financial-year form such as `LE/QTN/26-27/0001` resetting 1 April? (Replaces D14.) | `LE/QTN/<YYYY>/<NNN>` as in the template, resets 1 January | BUSINESS_RULES §6, DATABASE |
| D37 | Pipes and rods: the template's Qty shows kg (e.g. 25 kg). Should the PDF also show the number of lengths (e.g. `20 ft × 10 nos`)? | Size / length column shows `<size> / 20 ft × 10 nos`; Qty shows the estimated or weighed kg | EXPORTS §1 |
| D38 | The template has a per-foot line (handrail, unit `ft`). Add a "per foot" pricing unit? | Add unit `ft`: amount = feet × rate, no weighing | BUSINESS_RULES §2, PRODUCT_CATALOG |
| D39 | Text style: one-page template uses CAPITALS and "SS"; two-page uses Title Case and "Stainless Steel". Which one for both? | One-page style (CAPITAL headings), item names as stored in the catalog | EXPORTS §1 |
| D40 | Footer icons (phone, map pin, mail) are small vector drawings, not pictures. Allowed under "no images"? | Allowed: they are part of the template, not product photos | EXPORTS §1 |
| D41 | Add "Page 1 of 2" on multi-page quotations? Show "Rev N" next to the number after an approved quotation is edited? | Page numbers on multi-page PDFs only; "Rev N" only when N ≥ 1 | EXPORTS §1 |
| D27 | Office contact numbers, address and terms printed on quotations and bills | Owner provides; editable in Settings | settings |

## Waiting for input files

| ID | Needed | Placeholder in use | Where to put it |
|---|---|---|---|
| D31 | **Bill PDF format** (sample from owner, separate from quotation) | Layout in EXPORTS §3 | `design/bill-format/` |
