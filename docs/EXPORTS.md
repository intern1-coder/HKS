# Exports (PDFs and CSV)

PDFs are rendered on the server with WeasyPrint from HTML/CSS templates in
`backend/app/pdf/templates/` (ADR 0007, D34). Fixed for every PDF: A4 portrait, **no images**
(the template's vector footer icons only, D40), saved to the device and shareable (WhatsApp,
email, print), screen and PDF show the same server values, **no GST of any kind** (no GST lines,
tax percentages, GSTIN or HSN codes; rates include all taxes, D11/D12), no paid PDF API. Bill PDFs
come only from the frozen bill snapshot and never change after issue.

## 1. Quotation PDF (owner's format, D30)

The full layout, colours, fonts and field sources are in `docs/pdf/quotation/README.md`,
next to the two template PDFs. Summary:

- Header on every page: charcoal box with the company name only (no tagline); "QUOTATION" on the right.
- Page 1 only: customer block (name, phone, town) with Quotation No and Quotation Date; "Quoted by" strip with
  the salesperson and office contact.
- Table: `#`, Item description, Size / length, Unit, Qty, Rate (₹), Amount (₹); header repeats
  on every page, rows striped, a row never splits, numbering continues across pages.
- Last page only: Sub Total, (Discount, Round off when not zero), TOTAL box, "Estimate" when any amount is
  estimated, Note, the quotation's own notes, Terms. Internal notes are never printed.
- Company phone, address, email and terms are placeholders until the owner sends them (D27) and A6 adds settings.
- Footer on every page: phone, address, email, charcoal band.
- Rows per page are fixed: 12 on page 1, 16 on each later page; the totals go on a new page when they do not fit
  (`docs/pdf/quotation/README.md`, "Rows per page"). "Page x of y" on multi-page PDFs, in the bottom band (D42).
- Per-kg lines (pipes, rods): kg only (D37). Size / length shows size and length option; Qty
  shows the estimated kg until weighed, then the actual kg.gm.
- Style of the one-page template for every quotation: CAPITAL headings, short item names such as
  `SS Pipe` (D39). Items and units in the templates are placeholders until the item list (D38). The note reads "Pipe and rod amounts are final after weighing (kg.gm) when the bill is made." (D52).
- File name `Quotation-LE-QTN-2026-001.pdf`. Rendered on demand from current data; available
  from `confirmed` onward (FR-32).
- Offline: no PDF. The confirmation screen is marked "PROVISIONAL, number pending" and the PDF
  button says "Needs connection". PDFs downloaded earlier stay on the device and can be shared
  offline.

## 2. Loading slip (removed)

Not needed: staff take the items out in front of the customer and bill what is taken (D48).

## 3. Bill PDF (owner's format, D31; no tax lines, D12)

Full layout, colours, fonts and checks are in `docs/pdf/bill/README.md`, next to the two
templates. Summary: titled **INVOICE** (internal bill, not a GST invoice); header with
"Lakshmi Enterprises", address, phone and the LE monogram (no tagline, D43); Billed To with
Invoice No. `LE/INV/2026/001`, Invoice Date and Quotation No. (not on direct bills, D46/D47); table `#`, Item description (name + size line),
Unit, Qty, Rate (INR), Amount (INR); last page: Subtotal, Total, amount in words (Indian system),
"Thank You!"; contact row on every page (D45); "Page x of y" on multi-page bills.

Rendered **only from the bill snapshot** at issue and stored in S3 (`pdf_key`); the issued PDF
never changes. Actual weights and final amounts only, never "estimate". Cancelled bills carry a
light-grey "CANCELLED" watermark. File name `Invoice-LE-INV-2026-001.pdf`.

## 4. CSV for accountants

`/api/exports/quotations.csv?from&to`: one row per line of approved/billed quotations and
bills: date, number, bill number, customer, town, item, quantity, unit, weight kg, rate,
amount, salesperson. Amounts in rupees with 2 decimals (`1234.50`), UTF-8 with BOM for Excel.

## 5. Owner reports (FR-95–FR-99, D50)

Landscape A4 PDF (WeasyPrint, same fonts and charcoal palette as the quotation; header with
"Lakshmi Enterprises", report name, range and "Generated <date time IST>"; footer "Page x of y")
or an Excel workbook (openpyxl).

| Report | Columns |
|---|---|
| Summary | period (day or week), quotations made, confirmed, approved, unapproved, bills issued, direct bills, cancelled bills, bill total ₹, average bill ₹; a block per salesperson |
| Items | item, size, unit, quantity, weight kg (per-kg items), amount ₹, number of bills |
| Bills | bill no., date, customer, town, salesperson, source, item, size, quantity, unit, weight kg, rate ₹, amount ₹, bill total ₹ |

Excel: one sheet per report, header row frozen, money as numbers with 2 decimals and `₹#,##,##0.00`
format, weights with 3 decimals, dates as real dates, a totals row. No GST columns. Totals equal the
sum of the issued bills' snapshots exactly.

## Changing a format

Put the owner's sample in `docs/pdf/quotation/` or `docs/pdf/bill/`, update the
layout here, close D30/D31 in `00-decisions.md`, and change only the matching template in
`backend/app/pdf/templates/`. Its test cases (`tests/cases/PHASE_B_STAFF_APP.md`) must be updated on the same branch.
