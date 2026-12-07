# Quotation PDF format (D30, received 2026-12-07)

The developer's templates. All item data in them is dummy (synthetic).

| File | What it shows |
|---|---|
| `quotation-template-one-page.pdf` | 6 lines; everything on one A4 page |
| `quotation-template-two-page.pdf` | 18 lines; 12 on page 1, 6 on page 2 with totals, note and terms |

Both are A4 portrait (210 × 297 mm), text only. They contain no raster images. The three
footer icons are vector drawings. The layout below is what `backend/app/pdf/templates/quotation.html`
must reproduce (ADR 0007). Open questions about the templates are D36–D41 in
`docs/00-decisions.md`.

## Look

| Token | Value | Used for |
|---|---|---|
| Charcoal | `#414143` | name box, table header row, Total box, bottom band |
| Row tint | `#EFEFF0` | every second table row |
| Strip | `#F5F5F5` | "Quoted by" strip |
| Rule | `#D8D8DA` | thin lines under the customer block, table and above the footer |
| Text | charcoal on white; white on charcoal | |
| Body font | **Carlito** (open font, same widths as Calibri), regular and bold | all text except below |
| Serif font | **Tinos** (open font, same widths as Times New Roman) | tagline in the name box, "Terms & Conditions" heading |

Margins about 15 mm left and right, 8 mm top. Fonts are bundled with the template, never taken
from the server, so output is identical everywhere. Carlito contains the ₹ sign.

## Layout, top to bottom

1. **Header** (every page)
   - Left: charcoal box (about 56 × 25 mm) with the company name in white bold, a thin white
     line, and the tagline "Stainless Steel and HPL Sheets" in Tinos.
   - Right: the word "QUOTATION" in large bold charcoal (about 27 pt).
2. **Customer block** (every page)
   - Left: label "QUOTATION TO", customer name (16 pt bold), "Phone: …", "Town/City: …".
   - Right: "Quotation No" and "Quotation Date" labels, values right-aligned in bold.
   - Date format `07 December 2026` (IST).
   - A thin rule below.
3. **Quoted-by strip** (every page): light grey strip. Left: "Quoted by: <salesperson full
   name>". Right: "Office Contact: <office phone>".
4. **Items table** (header row repeats on every page)

   | Column | Align | Source |
   |---|---|---|
   | `#` | left | line number, two digits (`01`), continues across pages (`13` on page 2) |
   | Item description | left | product name + grade/variant (wraps; a row never splits across pages) |
   | Size / length | left | variant size; sheet size; length option such as `20 ft` |
   | Unit | centre | `kg`, `pcs`, `sheets`, `ft` (D38) |
   | Qty | centre | quantity in that unit (per-kg lines: kg, see D37) |
   | Rate (₹) | right | `285.00`, Indian grouping, no ₹ sign in rows |
   | Amount (₹) | right | `7,125.00` |

   Header row charcoal with white bold labels. Rows about 12 mm high, alternating white and tint.
   A thin rule after the last row.
5. **Totals and note** (last page only, kept together)
   - Right: "Sub Total" row, then a charcoal "TOTAL" box with white bold `₹ 63,765.00`.
   - Discount and round-off rows appear between them only when not zero (BUSINESS_RULES §2).
   - Left (one page) or below (two pages): "NOTE" with the note text from settings:
     "Pipe and rod amounts are finalized after weighing at delivery. Rates are valid for 15 days."
6. **Terms & Conditions** (last page only): Tinos heading, bullet list from settings.
7. **Footer** (every page, fixed to the bottom): thin rule; three columns with vector icons:
   Phone, Address (two lines), Email; then a charcoal band to the bottom edge.

## Fields and where they come from

| On the PDF | Source |
|---|---|
| Company name, tagline, office contact, phone, address, email, note, terms | `settings` (editable by the owner) |
| Quotation No, Quotation Date | `quotations.number`, `quoted_at` (server time, shown in IST) |
| Customer name, phone, town | the quotation's customer |
| Quoted by | the salesperson's `full_name` |
| Lines, Sub Total, TOTAL | server-calculated values (`BUSINESS_RULES.md` §2), never the browser preview |

## Two pages

The renderer flows the lines and decides the page count. Nothing is chosen by hand. Header,
customer block, quoted-by strip, table header and footer repeat on every page. Totals, note and
terms come only after the last line and are never split from each other. With the template's
spacing, about 6 to 7 lines fit on a single page and 12 fit on each page that continues.

## Checked against our rules

| Rule | Template | Result |
|---|---|---|
| No images in quotations | no raster images; only three vector footer icons | OK (icons: D40) |
| No GST, tax % or GSTIN (D11) | none | OK |
| Salesperson shown above the items | "Quoted by" strip | OK |
| Weights note for pipes and rods | note under totals | OK |
| 15-day validity matches the 15-day delete | "Rates are valid for 15 days." | OK |
| Number format (earlier default `LE/26-27/0001`) | `LE/QTN/2026/001` | Template adopted as default; confirm: D36 |
| Pipes sold in 12/20 ft lengths with estimated kg | Qty shows kg only, no count of lengths | Question: D37 |
| Units pcs, sheets, lengths, kg | also `ft` (handrail per foot) | Question: D38 |
| One style | one-page uses CAPITALS and "SS"; two-page uses Title Case and "Stainless Steel" | Question: D39 |
| Page numbers on multi-page PDFs | none | Question: D41 |
