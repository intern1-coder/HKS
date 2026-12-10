# Product requirements (PRD)

Requirement IDs (`FR-xx`, `NFR-xx`) are used in `traceability.csv`, commit messages and
`PROGRESS.md`. Never renumber; add new IDs at the end of a group. `[Dxx]` points to an open
decision in `00-decisions.md`; build its safe default until answered.

## 1. Problem

Today a salesperson writes each quotation by hand. The same paper goes from customer
negotiation to the loading staff, who misread the handwriting, so items are missed or
wrongly delivered. There is no record of quotations, approvals or deliveries.

## 2. Users

| Role | Who | Summary |
|---|---|---|
| `owner` | K Ram and family | Everything, including users, settings, cancelling bills, reports |
| `sales` | Counter staff | Quotations end to end, approve (tick), bills incl. direct bills and weights |
| `office` | Office staff | Like sales, including approve [D35]; manages catalog and enquiries |
| `accountant` | Accountants | Read-only except editing the catalog (D56), PDF and CSV export, reports [D16, D51] |
| Visitor | Website customers | Browse products, send an enquiry; no login |

Staff who only take out items have no login of their own unless the owner creates one [D16].
Permissions per action are in `SECURITY.md`.

## 3. Staff app

### Sign-in and users
- FR-01 Staff sign in [D17]. No public sign-up; only users the owner created can sign in.
- FR-02 Owner adds, deactivates and changes the role of users.
- FR-03 Each quotation records who created and changed it, even on shared counter phones.

### Catalog
- FR-10 Owner and office add and delete categories and products; every signed-in user edits and hides them,
  including rates, and each edit is shown as "edited" (D56).
- FR-11 A product has name, category, description, grade, finish, sizes/variants, selling unit,
  default rate (staff only), "show on website" flag. No images (D57). Taxonomy: `PRODUCT_CATALOG.md`.
- FR-12 Stock is not tracked (D07).
- FR-13 Any staff user browses by category and searches by name/size.
- FR-14 The website shows the same catalog (published items only, never rates).

### Create a quotation
- FR-20 Customer name, 10-digit phone and town/city are required; address optional
  [D20]; no GSTIN [D11]. Known customers are suggested by phone.
- FR-21 Auto-filled: quotation number, date/time, salesperson, office contact number.
- FR-22 Add items from the catalog or as free text.
- FR-23 Quantity input follows the product's selling unit: pieces for fittings, sheets plus
  dimensions for sheets, number of 12 ft / 20 ft lengths for pipes and rods, kg, or job/sqft/rft
  for services. Rules: `BUSINESS_RULES.md` §1.
- FR-24 Line amounts and totals follow `BUSINESS_RULES.md` §2 [D10, D11].
- FR-25 Optional discount and round-off to the rupee.
- FR-26 Saving an incomplete quotation keeps it as `draft`.

### Review and confirm (the "billing counter" step)
- FR-30 When the salesperson taps **Done** in the editor, a **confirmation** screen shows a clean
  read-only summary, laid out like the PDF, to show the customer.
- FR-31 **Done** on the confirmation screen (after the customer agrees) sets status `confirmed`
  with a server timestamp and the quotation number [D35].
- FR-32 PDF / Share / Print appear only after confirmation.

### Quotation PDF
- FR-40 Generate a PDF of a confirmed quotation, saved on the device and shareable (WhatsApp,
  email, print).
- FR-41 Layout follows the owner's format [D30]; placeholder in `EXPORTS.md`.
- FR-42 No images in quotations or their PDF.

### Edit after save
- FR-50 Any quotation without an issued bill can be reopened and fully edited (add, change,
  remove lines; customer; rates; quantities).
- FR-51 Editing a `confirmed` quotation returns it to `draft` until confirmed again.
- FR-52 Editing an `approved` quotation creates a new revision and keeps it approved [D15].
- FR-53 Every change is logged with who, when, before and after.

### Approve
- FR-60 When the customer comes back within 15 days and accepts, any staff user who can create
  quotations (sales, office, owner) finds it by number and taps the **tick**: status `approved`,
  shown **green** [D35]. Approval time comes from the server clock. Quotation date and approval
  date are always shown side by side.
- FR-61 An approved quotation shows a **Make bill** action (Quotations list and detail). There is
  no delivery to-do list [D48].
- FR-62 (Removed 2026-12-07: no loading slip; staff take the items out in front of the customer.)
- FR-63 (Moved: weights are entered in the bill, FR-72.)
- FR-64 (Removed 2026-12-07: no delivery step; `billed` is the last status [D48].)

### Bill (from an approved quotation, or direct)
How it works at the counter: the customer comes back with the quotation, staff approve it, take
the items out and put them in front of the customer, and the bill is made from what is actually
taken, including anything added or removed then [D49].
- FR-70 **Make bill** exists only on **approved** quotations. It opens a **bill draft** with a copy
  of the quotation's lines. A direct bill starts an empty bill draft (FR-76).
- FR-71 The bill draft is fully editable before issue: add, remove or change items, quantities,
  rates and weights [D49]. The quotation itself does not change. Then a **Bill confirmation**
  screen lists every line (item, size, quantity, unit, actual weight, rate, amount); staff tick
  "Items and quantities checked" and issue.
- FR-72 Staff enter the **actual weight in kg.gm** for every pipe and rod line in the bill draft;
  the amount is recalculated. Every per-kg line needs a weight before issue; bills never show
  estimates.
- FR-73 At issue a bill gets its number [D13], server time, issuer, and a frozen copy of lines and
  totals; its PDF is rendered only from that copy.
- FR-74 An issued bill sets the quotation to `billed` and locks it. The owner can cancel the bill
  with a reason (kept on record); the quotation returns to `approved` and can be billed again.
- FR-75 Bill PDF has its own format [D31], no tax lines (internal bill, not a GST invoice) [D12],
  no images, shareable and printable. Bills from a quotation show its number under the Invoice
  Date [D46].
- FR-76 **Direct bill** [D47]: "New bill" (next to "New quotation") starts a bill draft for a
  walk-in customer who wants no quotation: customer name, phone, town and items. No quotation
  number, no confirmation screen for the customer, no approval, no quotation PDF.
- FR-77 A direct bill follows FR-71 to FR-73: weights, items-checked tick, issue; same number
  series and PDF without the quotation number line.
- FR-78 A **Bills** list shows drafts and issued bills with a "Direct" filter. Bill drafts not
  issued within 15 days are deleted; the quotation stays `approved`.
- FR-79 The sale ends when the bill is issued; there is no delivery step [D48].

### Quotation list
- FR-80 A Quotations section lists all quotations with filters (status, date range, salesperson,
  town) and search (customer name, phone, quotation number).
- FR-81 Rows show number, customer, town, total, status, quotation date, approval date, bill no.
- FR-82 Actions from the list: open, edit, confirm, PDF, cancel, and a **tick button** on each
  confirmed row that approves it; approved rows show a green tick.

### Automatic deletion
- FR-85 Quotations not approved are deleted 15 days after creation by a daily server job [D19].
- FR-86 Approved and billed quotations, and issued or cancelled bills, are never auto-deleted.
- FR-87 Quotations due within 3 days show "expires in N days".

### Website enquiries
- FR-90 Website enquiries appear in an **Enquiries** inbox (staff app and admin), newest first,
  with an unread badge.
- FR-91 Staff set status (new, contacted, converted, closed), add notes, tap to call/WhatsApp,
  and convert an enquiry into a draft quotation with customer details filled in.
- FR-92 New enquiries send a push notification to owner and office.

### Owner reports
- FR-95 A **Reports** screen for the owner and accountants [D50, D51] with a date range and quick presets: this week,
  last week, this month, last month (IST; weeks Monday to Sunday).
- FR-96 **Summary** for the range: quotations made, confirmed, approved and still unapproved;
  bills issued (count and total), direct bills vs bills from quotations, cancelled bills; average
  bill value; the same figures per salesperson; a week-by-week or day-by-day breakdown.
- FR-97 **Item quantities**: per item (product and size), quantity and unit sold, weight in kg
  for per-kg items, and amount, from issued bills only.
- FR-98 **Bill list**: every issued bill in the range with number, date, customer, town,
  salesperson, source (quotation or direct), item lines with quantities, and total.
- FR-99 Every report downloads as a **landscape A4 PDF** or an **Excel (.xlsx)** file. Money in
  rupees with paise as on bills; no GST of any kind [D11, D12]. Cancelled bills are excluded from
  totals and listed separately.

### Connectivity
- FR-110 The app works online. When the connection is lost or very weak, it switches to
  offline mode automatically (D05).
- FR-111 A status chip always shows good / weak network / offline with pending-change count.
- FR-112 Offline: browse cached catalog, view recent quotations, create and edit drafts with a
  provisional number; they sync automatically when the connection returns.
- FR-113 Confirm, approve, bills (drafts, weights, issue) need a connection. A conflicting change
  is shown side by side for the user to choose; nothing is overwritten silently.

## 4. Website

- FR-100 Home: who we are, what we sell, why us, request-a-quote call to action.
- FR-101 Category and product pages from the shared catalog, with grades, sizes,
  applications. No prices.
- FR-102 About: Hare Krishna Steel to Lakshmi Enterprises, the owner, location.
- FR-103 Knowledge pages: Indian steel industry, SS grades (202/304/316), HPL guide, care tips.
- FR-104 Contact: address, map, phone, WhatsApp button, hours.
- FR-105 Request a quotation form (name, phone, town, products, quantity notes, message) with
  spam protection; lands in the enquiries inbox (FR-90).
- FR-106 Light Marwadi touch in visuals and words, only where it looks good.
- FR-107 English first [D21].
- FR-108 SEO basics: titles, descriptions, sitemap, local keywords, Google Business link.

## 5. Non-functional

| ID | Requirement |
|---|---|
| NFR-01 | Installs on Android (Chrome) and iPhone (Safari, iOS 16.4+) from a link; no app stores. |
| NFR-02 | Usable at 360 px wide; main flows within 3 taps from Home. |
| NFR-03 | Quotation screen opens in under 2 s on a mid-range phone over 4G. |
| NFR-04 | Totals match to the paisa between screen, PDF and database. |
| NFR-05 | Every permission checked on the server; database not reachable from the browser. |
| NFR-06 | Daily automatic backups; weekly CSV export of approved/billed quotations and bills. |
| NFR-07 | Activity log for every quotation change, approval and bill action. |
| NFR-08 | Times shown in IST; Indian number format (1,23,456.00). |
| NFR-09 | Website Lighthouse 90+ (performance, accessibility, SEO) on mobile. |
| NFR-10 | Running cost target under about ₹3,000/month at launch [D22]. |
| NFR-11 | The API contract is complete before the screens are built: every endpoint has a mock, `docs/openapi.json` is generated from the app and checked in CI, and the front ends use a typed client generated from it. |

## 6. Out of scope (v1)

Stock tracking, payments, online ordering, customer logins, GST of any kind (quotations
and bills carry no GST, D11/D12), GST returns/e-invoicing, Tally integration, store app releases.
