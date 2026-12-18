# Quotation PDF format (D30, received 2026-12-07)

The developer's templates. All item data in them is dummy (synthetic).

| File | What it shows |
|---|---|
| `quotation-template-one-page.pdf` | 6 lines; everything on one A4 page |
| `quotation-template-two-page.pdf` | 18 lines; 12 on page 1, 6 on page 2 with totals, note and terms |

Both are A4 portrait (210 × 297 mm), text only. They contain no raster images. The three
footer icons are vector drawings. The layout below is what the two templates in `backend/app/pdf/templates/`
must reproduce (ADR 0007). Decisions about the templates: D36–D42 in
`docs/00-decisions.md`. The items and units in the templates are placeholders until the
developer supplies the item list (D38).

## Look

| Token | Value | Used for |
|---|---|---|
| Charcoal | `#414143` | name box, table header row, Total box, bottom band |
| Row tint | `#EFEFF0` | every second table row |
| Strip | `#F5F5F5` | "Quoted by" strip |
| Rule | `#D8D8DA` | thin lines under the customer block, table and above the footer |
| Text | charcoal on white; white on charcoal | |
| Body font | **Carlito** (open font, same widths as Calibri), regular and bold | all text except below |
| Serif font | **Tinos** (open font, same widths as Times New Roman) | "Terms & Conditions" heading |

Margins about 15 mm left and right, 8 mm top. Fonts are bundled with the template, never taken
from the server, so output is identical everywhere. Carlito contains the ₹ sign.

## Layout, top to bottom

1. **Header** (every page)
   - Left: charcoal box (about 56 × 25 mm) with only the company name "Lakshmi Enterprises" in
     white bold, centred. No tagline: the template's "Stainless Steel and HPL Sheets" line and the
     thin line above it are removed and that phrase appears nowhere on the PDF (developer,
     2026-12-07).
   - Right: the word "QUOTATION" in large bold charcoal (about 27 pt).
2. **Customer block** (every page, D59)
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
   | Item description | left | short product name + grade (`SS Pipe - 304 Grade`, D39) (wraps; a row never splits across pages) |
   | Size / length | left | variant size; sheet size; length option such as `20 ft` |
   | Unit | centre | `kg`, `pcs`, `sheets` (final list with the item list, D38) |
   | Qty | centre | quantity in that unit; pipes and rods in kg only (D37) |
   | Rate (₹) | right | `285.00`, Indian grouping, no ₹ sign in rows |
   | Amount (₹) | right | `7,125.00` |

   Header row charcoal with white bold labels. Rows about 12 mm high, alternating white and tint.
   A thin rule after the last row.
5. **Totals and note** (last page only, kept together)
   - Right: "Sub Total" row, then a charcoal "TOTAL" box with white bold `₹ 63,765.00`.
   - No discount row, round-off row or "Estimate" wording (D59).
   - Left (one page) or below (two pages): "NOTE": "Pipe and rod amounts are finalized after weighing at
     delivery. Rates are valid for 15 days." (D59), then the quotation's own note when it has one.
6. **Terms & Conditions** (last page only): Tinos heading, bullet list from settings; the three terms of the references (D59).
7. **Footer** (every page, fixed to the bottom, D40): thin rule; three columns, each a small
   charcoal line icon to the left of its label and value: phone handset left (about 15 mm from
   the left edge), map pin centre (Address, two lines), envelope right (Email). Then a charcoal
   band to the bottom edge. On multi-page PDFs the band carries "Page 1 of 2" in small white text,
   right-aligned (D42).

## Fields and where they come from

| On the PDF | Source |
|---|---|
| Company name, office contact, phone, address, email, note, terms | `settings` (editable by the owner) |
| Quotation No, Quotation Date | `quotations.number`, `quoted_at` (server time, shown in IST) |
| Customer name, phone, town | the quotation's customer |
| Quoted by | the salesperson's `full_name` |
| Lines, Sub Total, TOTAL | server-calculated values (`BUSINESS_RULES.md` §2), never the browser preview |

## Two layouts, chosen by fit

`backend/app/pdf/templates/quotation_one.html` follows the one-page reference (capital headings, totals beside the
note) and `quotation_many.html` the two-page reference (title-case headings, totals above the note). Positions
are measured from the two references.

- **One page** when the lines, totals, note, amount in words and terms fit above the footer: up to 6 ordinary lines
  (7 before the amount in words was added, D61). The rows are 12.7 mm, less (down to 12 mm) when that is what makes
  them fit.
- **Otherwise** page 1 holds **12 rows** and no totals; page 2 and every later page have the header, customer block,
  quoted-by strip and table head, and hold up to **16 rows** (`ROWS_ON_LATER_PAGES` in
  `backend/app/pdf/layout.py`; the owner may tune it from 16 to 18). Every page, a single page too, says "Page X of N" (D61). Rows are 12 mm, as on the references, and
  shrink only on a page that has more rows than fit at 12 mm (16 rows are 9.2 mm).
- On the last page only (D61): Sub Total and TOTAL, the note, **Amount in words** (Indian system, under the note), Terms &
  Conditions and "Thank You!" (italic, at the right of the terms). Under them, when a line is pending approval, the
  note "★ = item catalogue mein approved nahi; owner verified item list ke liye bina star." (D62).
- Logo (D61): the owner's logo (`backend/app/pdf/assets/logo.png`, set by `LOGO_FILE` in `layout.py`) stands in the header
  between the company box and the title.
- A line pending approval prints a ★ after its description (D62).
- Totals, note and terms are on the last page: below the rows when no more than 8 rows are on it, otherwise on a
  page of their own.

| Items | Layout and rows per page |
|---|---|
| 1 to 6 | one page |
| 7 to 12 | 2 pages: all the rows, then the totals |
| 13 to 19 | 12, then the rest with the totals |
| 20 to 28 | 12, the rest; totals on a new page |
| 29 to 35 | 12, 16, then the rest with the totals |
| 36 to 44 | 12, 16, the rest; totals on a new page |

A line whose text is taller than a row counts as two or more rows, so that no row is cut off. A long note on the
quotation (500 characters at most) leaves room for fewer rows.

## Where the printed PDF differs from the references

| Reference | Printed | Why |
|---|---|---|
| "Stainless Steel and HPL Sheets" and a thin line under the name | name only, centred in the box (about 3 mm lower) | D43 |
| no page numbers in the files | "Page x of y" in the bottom band when there is more than one page | D42, D59 |

The footer icons are the vector paths of the references. Text positions match within 0.8 mm, apart from the name. Things the
references never show are printed when a quotation has them: its own note, a line note, "(Edited)" after the number of an approved quotation that was edited (D41).

## Checked against our rules

| Rule | Template | Result |
|---|---|---|
| No images in quotations | no raster images; only three vector footer icons | OK (icons kept, D40) |
| No GST, tax % or GSTIN (D11) | none | OK |
| Salesperson shown above the items | "Quoted by" strip | OK |
| Weights note for pipes and rods | note under totals | OK (D59 wording) |
| 15-day validity matches the 15-day delete | "Rates are valid for 15 days." | OK |
| Number format | `LE/QTN/2026/001` | Adopted (D36) |
| Pipes and rods | Qty in kg only | Adopted (D37) |
| Units and items | placeholders incl. `ft` | Final list from the developer (D38) |
| One style | one-page CAPITALS and "SS" vs two-page Title Case | One-page style (D39) |
| Page numbers | none in the template | "Page 1 of 2" in the bottom band (D42) |
| Note text | "finalized after weighing at delivery" | Kept as on the references (D59) |
