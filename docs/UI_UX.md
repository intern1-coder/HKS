# Screens (UI/UX)

Mobile-first for the staff app (360–430 px), sidebar layout from 1024 px for office and
accountants. Every screen has loading, empty and error states. Screen IDs (S1…, W1…) are used
in Figma frame names, test cases and branch reports.

## Staff app (`frontend/staff`)

Bottom tabs: **Home · Quotations · Bills · Catalog · More** (More: Reports (owner, accountant), Enquiries, Customers,
Settings, Users, Admin catalog, Logout). Floating **+ New quotation** on Home and Quotations.
Header shows the **connection chip** (green / amber "Weak network" / red "Offline · N waiting").

| ID | Screen | Route | Content | Milestone |
|---|---|---|---|---|
| S1 | Login | `/login` | email, password, error without revealing which is wrong | B2 |
| S2 | Install help | `/install` | Android and iPhone steps; auto-card on iPhone Safari | B2 |
| S3 | Home | `/` | **New quotation** and **New bill** buttons side by side; counts (drafts, to approve, approved to bill, bill drafts, new enquiries), expiring soon | B6 |
| S4 | Catalog categories | `/catalog` | category grid with images | B3 |
| S5 | Product list | `/catalog/[category]` | search, filter by grade/size | B3 |
| S6 | Product detail | `/catalog/p/[slug]` | full-screen swipe gallery, specs, sizes, staff rate | B3 |
| S7 | Quotation editor | `/quotations/new`, `/quotations/[id]/edit` | customer (phone first, autofill), lines, sticky totals bar, Done (to confirmation) | B4 |
| S8 | Add item sheet | bottom sheet in S7 | search → variant → unit-aware quantity → rate | B4 |
| S9 | Confirmation | `/quotations/[id]/review` | PDF-like read-only view shown to the customer; Done = confirm; then PDF / Share / Print | B4 |
| S10 | Quotation detail | `/quotations/[id]` | status timeline with times (quoted, confirmed, approved, billed), actions incl. **Make bill** when approved, activity log | B4 |
| S11 | Quotations list | `/quotations` | search by quotation number (also name/phone), status tabs, filters, "expires in N days" badge; tick button on confirmed rows, green tick on approved rows | B4 |
| S12 | Bills list | `/bills` | drafts and issued bills, filters (status, date, Direct), search by bill or quotation number, name, phone | B5 |
| S13 | Bill editor | `/bills/new` (direct), `/bills/[id]/edit` | opened by Make bill (copy of the approved quotation's lines, quotation number shown) or New bill (empty, D47); add, remove, change items, quantities, rates; kg.gm weight on every pipe/rod line; sticky totals; Done → S14 [D49] | B5 |
| S14 | Bill confirmation | `/bills/[id]/confirm` | line-by-line check, "Items and quantities checked" tick, Issue bill, then Bill PDF / Share / Print | B5 |
| S15 | Enquiries inbox | `/enquiries` | unread badge, status, call/WhatsApp, Convert to quotation | B6 |
| S16 | Customers | `/customers` | search, history | B6 |
| S17 | Admin catalog | `/admin/catalog` | category/product CRUD, image upload, publish toggle | B3 |
| S18 | Users | `/admin/users` | invite, role, deactivate | B2 |
| S19 | Settings | `/admin/settings` | company details, terms | B6 |
| S21 | Reports (owner, accountant) | `/reports` | presets (this week, last week, this month, last month) and custom range; tabs Summary, Items, Bills; Download PDF (landscape) / Excel | B8 |
| S20 | Sync & conflicts | `/sync` | pending outbox items, Sync now, conflict compare (device vs server) | B7 |

### Behaviour notes

- **S7/S8 quantity input** switches by unit (`BUSINESS_RULES.md` §1): stepper for pcs; sheets +
  size chips + thickness; lengths + `12 ft | 20 ft` toggle + rate/kg + optional est. weight.
- Totals bar shows server totals after each save; while typing it shows a preview from
  `frontend/shared/preview` labelled "preview"; "Estimate" chip while weights are pending.
- Draft is also kept in IndexedDB every few seconds so a dropped connection loses nothing.
- Status buttons appear only when allowed for the role and status (same rules as the API).
- Approve: tap the tick on a confirmed quotation, confirm once ("Customer approved?"); the tick
  turns green and the server approval time shows next to the quotation date [D35].
- Offline: actions needing the server are disabled with a one-line reason.
- PWA (`vite-plugin-pwa`): manifest "Lakshmi Staff", icons 192/512 + maskable, standalone; "New version available"
  toast.

## Website (`frontend/web`)

| ID | Page | Route | Content | Milestone |
|---|---|---|---|---|
| W1 | Home | `/` | hero (steel + warm Marwadi accent), categories, why us, enquiry CTA, map | C2 |
| W2 | Products | `/products` | all categories | C3 |
| W3 | Category | `/products/[category]` | product cards, filters | C3 |
| W4 | Product | `/products/[category]/[product]` | gallery, grades, sizes, uses, "Request a quote for this" | C3 |
| W5 | About | `/about` | Hare Krishna Steel → Lakshmi Enterprises story | C5 |
| W6 | Steel guide | `/guide`, `/guide/[slug]` | Indian steel industry, SS grades, HPL guide (MDX) | C5 |
| W7 | Contact / Request a quote | `/contact` | form (FR-105), map, WhatsApp, hours | C4 |
| W8 | Privacy | `/privacy` | how form data is used | C4 |

Website pages are pre-rendered to static HTML at build time (D32) so search engines see full
content; the contact form is the only interactive part.

Marwadi touch (decided in Figma, subtle): a "Khamma Ghani" style greeting, thin bandhani or
leheriya dividers, saffron/maroon accents on steel greys. No prices anywhere on the website.
