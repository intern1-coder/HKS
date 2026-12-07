# ADR 0007: PDFs rendered on the server from HTML/CSS with WeasyPrint

Status: **Accepted** (devvvv, 2026-12-07). Closes D34. Quotation layout: D30 (received).
Bill layout: still waiting for D31.

## Context
The developer supplied the quotation templates (`design/quotation-format/`). They are clean A4
documents with a dark header box, a striped table that repeats its header on every page, a
totals box, a note, terms and a fixed footer. PDFs must look the same on every phone, never carry
images, use only server values, and must not need a paid service.

## Options
1. **WeasyPrint** (Python, HTML + CSS to PDF, BSD licence).
2. **ReportLab** (Python, drawing API).
3. **Browser print** in the staff app.
4. A paid PDF API.

## Decision
WeasyPrint, inside the FastAPI backend, with one Jinja2 HTML template and one CSS file per
document in `backend/app/pdf/templates/` and the fonts (Carlito, Tinos) in `backend/app/pdf/fonts/`.

Why:
- The template's design maps directly to HTML and CSS. Changing the layout later means editing a
  template, not code.
- It handles what the two-page template needs: table header repeated on each page, header and
  footer on every page (`position: fixed` / `@page` boxes), rows never split
  (`break-inside: avoid`), totals kept together, page counters.
- It runs in our Python service with the server's own values, so the PDF can never disagree with
  the API totals (NFR-04). Free, no customer data sent anywhere.

Rejected: ReportLab (every box positioned by hand, slow to match and to change); browser print
(differs between iPhone Safari and Android Chrome, unreliable page breaks, cannot store a fixed
bill file); paid API (monthly cost and customer data leaves our servers).

## Consequences
- The API image installs WeasyPrint's system libraries (Pango) and the bundled fonts;
  CI renders the sample fixtures to prove the image works.
- PDFs need a connection. That matches the rule that confirming needs a connection (FR-113).
  The staff app keeps each downloaded PDF on the device so it can be shared again offline.
- Quotation PDFs are rendered on demand from current data (quotations can be edited).
  Bill PDFs are rendered once from the frozen snapshot at issue and stored in S3 (`pdf_key`).
- Loading slips use the same template style without prices.
