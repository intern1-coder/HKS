# Exports (PDFs and CSV)

All PDFs are generated **on the server** by the API with WeasyPrint from Jinja2 HTML + CSS
templates in `backend/app/templates/pdf/` (ADR 0005; ReportLab as fallback; no paid PDF API).
A4 portrait. The staff app downloads them, saves them to the device
and shared through the Web Share API (WhatsApp, email, print). **No images** in any of them
(an optional text logo only). The Review and Bill confirmation screens show the same layout as
HTML from the same data, so screen and PDF match.

Endpoints: `GET /api/quotations/{id}/pdf`, `GET /api/quotations/{id}/loading-slip.pdf`,
`GET /api/bills/{id}/pdf` (`docs/API.md`).

## 1. Quotation PDF (placeholder until D30)

Template `quotation.html`. Available after confirmation (FR-32). File name
`Quotation-LE-26-27-0042.pdf`.

```
LAKSHMI ENTERPRISES                           QUOTATION
<address> · <phone>                           No: LE/26-27/0042   Rev 1
                                              Date: 07-12-2026
To: <Customer>, <Town>  Ph: <phone>           Approved: 09-12-2026 (if approved)
-----------------------------------------------------------------------------
#  Item / size                  Qty    Unit      Rate          Amount
1  SS 304 pipe 1.5" x 1.2mm     10     20 ft L   ₹245.00/kg    ₹24,500.00 (est.)
2  SS elbow 1.5"                24     pcs       ₹85.00        ₹2,040.00
-----------------------------------------------------------------------------
                       Subtotal · Discount · Round off · TOTAL (Estimate if weights pending)
Notes / terms
Prepared by: <salesperson>                              For Lakshmi Enterprises
```

Offline: no PDF; the staff app shows the same layout as a print-ready HTML page marked
"PROVISIONAL, number pending". The real PDF is available after sync.

## 2. Loading slip

Template `loading_slip.html`. From an approved quotation. No prices. Large text (14 pt+),
one row per line: item, size, quantity, unit, length option, sheet size, an empty box for the
weight and a tick box. Header: quotation number, customer, town, approval date.

## 3. Bill PDF (placeholder until D31; tax per D12)

Template `bill.html`. Rendered **only from the bill snapshot**, once at issue, and stored in the
private S3 bucket; later downloads return that stored file. Same structure titled
**BILL**, with bill number and bill date, quotation number and approval date as reference, actual
weights and final amounts (never "estimate"). Cancelled bills print with a "CANCELLED" watermark.
File name `Bill-LE-B-26-27-0007.pdf`.

## 4. CSV for accountants

`/api/exports/quotations.csv?from&to`: one row per line of approved/delivered quotations and
bills: date, number, bill number, customer, town, item, quantity, unit, weight kg, rate,
amount, salesperson. Amounts in rupees with 2 decimals (`1234.50`), UTF-8 with BOM for Excel.

## Changing a format

Put the owner's sample in `design/quotation-format/` or `design/bill-format/`, update the
layout here, close D30/D31 in `00-decisions.md`, and change only the matching `*Document`
template. Its test cases (`tests/cases/PHASE_B_STAFF_APP.md`) must be updated in the same PR.
