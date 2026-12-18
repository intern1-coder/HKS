# Bill (invoice) PDF format (D31, received 2026-12-07)

The developer's invoice templates. All item data in them is dummy (synthetic). The document is
an **internal bill**, not a GST tax invoice (D12), titled "BILL" (the owner's sample says "INVOICE"; bill and invoice are the same thing here, D61).

| File | What it shows |
|---|---|
| `invoice-template-one-page.pdf` | 6 lines; amount in words, contact details and "Thank You!" on one A4 page |
| `invoice-template-two-page.pdf` | 24 lines; 18 on page 1, 6 on page 2 with totals and "Thank You!" |

Both are A4 portrait, text only: no raster images. The "LE" monogram is text in a box, and the
contact icons are vector drawings (same as the quotation, D40). Rendering: ADR 0007. Items and
units in the templates are placeholders until the item list arrives (D38).

## Look

Same palette and fonts as the quotation (`../quotation/README.md`): charcoal `#414143`, row tint
`#EFEFF0`, light block `#E4E4E5`; **Carlito** for most text, **Tinos** (bold) for item names,
"Billed To:", the customer name and the "Thank You!" line (italic).

Page furniture (every page):
- A thin charcoal vertical line about 28 mm from the left edge, from the top to the footer.
- The word **BILL** (**INVOICE** on the sample) in very large bold charcoal capitals, rotated to read bottom to top, in
  the left margin beside the table.
- Bottom left: a tall charcoal block with a small light-grey block below it.
- A charcoal bar along the bottom edge, from the vertical line to the right edge.

## Layout, top to bottom

1. **Header** (every page)
   - Left: "Lakshmi Enterprises" in bold, then the address (two lines) and "Phone: …" in small
     grey text. No tagline anywhere (D43).
   - Right: a charcoal square with a thin white inner border, "LE" in large white serif letters,
     a short white rule and "Lakshmi Enterprises" in very small white text.
   - A thin rule below.
2. **Billed to and invoice details** (every page)
   - Left: "Billed To:" (Tinos bold), customer name (Tinos bold, large), "Phone: …",
     "Town/City: …".
   - Right: "Bill No." and "Bill Date" labels in grey with bold values, then
     "Quotation No." in the same style for bills made from a quotation (D46); direct bills leave
     that line out (D47). A thin rule below.
   - Date format `07 December 2026` (IST).
3. **Items table** (header row repeats on every page)

   | Column | Align | Source |
   |---|---|---|
   | `#` | centre | `01`, `02`, …; continues across pages (`19` on page 2) |
   | Item description | left | line 1: short item name + grade in Tinos bold (`SS Pipe - 304 Grade`, D39); line 2: size / length in small grey text |
   | Unit | centre | `kg`, `pcs`, `sheets` (final list with D38) |
   | Qty | centre | quantity; for pipes and rods the **actual weighed kg.gm** (`180.250`), never an estimate |
   | Rate (INR) | right | `285.00` |
   | Amount (INR) | right, bold | `7,125.00` |

   Header row charcoal with white bold labels; rows alternate white and tint; a row never splits
   across pages.
4. **Totals** (last page only, kept together): "Subtotal" row, then a charcoal "Total" box with
   white bold `₹ 63,765.00`. Discount and round-off rows only when not zero. Indian digit grouping
   everywhere (`₹ 1,31,275.00`, not `131,275.00` as in the two-page sample).
5. **Amount in words** (last page): small label "Amount in words", then italic Tinos text in the
   Indian system: "Rupees One Lakh Thirty-One Thousand Two Hundred Seventy-Five Only"; paise added
   when not zero ("… and Fifty Paise Only").
6. **Thank You!** (last page): large italic Tinos "Thank You!" with "We appreciate your business."
   below it.
7. **Contact details** (every page, D45): thin rule; three columns with vector icons: Phone,
   Address (two lines), Email. The last page also carries "Thank You!" above them. "Page 1 of 2" on multi-page bills, small, at the right of the
   bottom bar (as D42 for quotations).

## Fields and where they come from

All values come from the **bill snapshot** frozen at issue (`bills.snapshot`), never from live
data, so a reprint is always identical.

| On the PDF | Source |
|---|---|
| Company name, address, phone, email | settings, copied into the snapshot at issue |
| Bill No., Bill Date | `bills.number` (D13), `issued_at` in IST |
| Quotation No. | the source quotation's number; absent for direct bills |
| Billed to | the quotation's customer at issue |
| Lines, Subtotal, Total, amount in words | snapshot lines and totals with actual weights |

## Two layouts, chosen by fit

`backend/app/pdf/bill.py` plans the pages; positions are measured from the two templates.

- **One page** (the one-page template) when the lines, totals and amount in words fit above the contact list: at
  most 12 lines (`ROWS_ON_PAGE_1`, D61). Up to 8 rows are as tall as the template's (12.6 mm); more rows are set smaller.
- **Otherwise** every page has the header, customer and table head of page 1. Page 1 holds **12 rows** and each later page up to **16** (`ROWS_ON_PAGE_1` and `ROWS_ON_LATER_PAGES` in
  `backend/app/pdf/layout.py`, D61; the owner's sample had 18 on page 1). The last page also holds the totals, so it takes fewer rows (about 11). The
  totals, amount in words and "Thank You!" are on the last page only; every page has the contact row and
  "Page X of N", a single page too (D61). A last page with few rows uses the larger rows of the template's second page.

Where the printed PDF differs from the templates: the number is `LE/B/<NNNN>` (D13); amounts use Indian grouping; the
amount in words is printed on multi-page bills too (FR-75); "Page x of y" (D42).

## Checked against our bill rules

| Rule | Template | Result |
|---|---|---|
| No GST, tax %, GSTIN or HSN (D12) | none | OK |
| Only "Lakshmi Enterprises", no tagline (D43) | name, address, phone; LE monogram | OK |
| No images | text and vector icons only | OK |
| Actual weights, no estimates | Qty column; no weighing note | OK (Qty shows kg.gm) |
| Own number series (D13) | `LE/INV/2026/001` | Not adopted: bills print `LE/B/0001`, never reset (D13, 2026-12-11) |
| Indian digit grouping | two-page total shows `131,275.00` | Fixed to `1,31,275.00` |
| Same parts on one and two pages | two-page has no amount in words and a different footer | Amount in words always; contact row on every page, Thank You! on the last (D45) |
| Link to the quotation | no quotation number on the bill | "Quotation No." under Bill Date when there is one (D46) |
| Cancelled bills | no design | "CANCELLED" diagonal watermark in light grey (A5 plan) |

The items-checked confirmation screen (S14) is in the app, not on the PDF.
