# Exports (PDFs and CSV)

**How PDFs are generated is open (D34).** The owner will supply the quotation and bill templates
first ([D30], [D31]); the PDF approach is planned after that. What is fixed already: A4 portrait,
**no images** (an optional text logo only), saved to the device and shareable (WhatsApp, email,
print), screen and PDF show the same data, **no GST of any kind** (no GST lines, tax percentages,
GSTIN or HSN codes; rates include all taxes, D11/D12), bill PDFs come only from the frozen bill snapshot and
never change after issue, and no paid PDF API is planned.

The layouts below are placeholders until the templates arrive.

## 1. Quotation PDF (placeholder until D30)

Quotation document. Available after confirmation (FR-32). File name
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

Offline: the review screen is marked "PROVISIONAL, number pending"; whether a provisional PDF
can be made offline is part of D34.

## 2. Loading slip

Loading slip document. From an approved quotation. No prices. Large text (14 pt+),
one row per line: item, size, quantity, unit, length option, sheet size, an empty box for the
weight and a tick box. Header: quotation number, customer, town, approval date.

## 3. Bill PDF (placeholder until D31; no tax lines, D12)

Bill document. Rendered **only from the bill snapshot**; the issued PDF never changes (storing
the file in the private S3 bucket is the default). Same structure titled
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
template. Its test cases (`tests/cases/PHASE_B_STAFF_APP.md`) must be updated on the same branch.
