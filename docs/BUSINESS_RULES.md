# Business rules

Authoritative implementation: pure Python functions in `backend/app/domain`, unit-tested with
pytest. The staff app's labelled preview uses a TypeScript copy in `frontend/shared/preview`; both
must pass the same golden cases in `tests/fixtures/rules/*.json`. The server value always wins.
Open questions are marked `[Dxx]`.

## 1. Units and quantity input

| Selling unit | Used for | Quantity entered as | Extra fields |
|---|---|---|---|
| `pcs` | fittings, pillars, gates, hardware, furniture | whole number ≥ 1 | — |
| `sheet` | SS sheets, HPL sheets | whole number of sheets | width × length (mm, picked from 8×4 ft, 10×4 ft or custom), thickness (mm) |
| `length` | pipes, rods, sections | whole number of lengths | `length_option` 12 ft or 20 ft (required) |
| `kg` | coils, cut pieces | weight in kg.gm | — |
| `sqft`, `rft`, `job` | services (buffing, cutting) | number, up to 2 decimals | — |

Display conversions: 1 ft = 304.8 mm; sheets shown in feet when they match a standard size.

## 2. Money and weight

- Money in **paise** (integer). ₹245.50 = 24550. Weight in **grams** (integer). 12.345 kg = 12345.
- `parseKgGm("12.345")` → 12345; `"12.3"` → 12300; `"12"` → 12000; more than 3 decimals or
  negative → validation error. `formatKg(12345)` → `12.345 kg`.
- Display: `₹1,23,456.00` (`en-IN`), weights to 3 decimals.
- Rounding: every multiplication rounds **half up to the paisa** once, per line.

Line amount, by pricing basis [D10]:

| Basis | Formula | When estimated |
|---|---|---|
| `per_unit` | `amount = round(quantity × rate_paise)` | never |
| `per_kg` | `amount = round(weight_grams × rate_paise / 1000)` using actual weight if entered, else estimated weight, else 0 | until actual weight is entered (`is_estimate = true`) |

Quotation totals:
- `subtotal = Σ line amounts`
- `total = subtotal − discount + round_off`; `round_off` brings the total to the nearest rupee
  (−50 to +50 paise) when "round off" is on.
- `has_estimates = any per_kg line without actual weight`. Shown as "Estimate" on screen and PDF.
- Taxes: rates include all taxes. No GST lines, tax percentages or GSTIN anywhere [D11, D12].

## 3. Quotation statuses

```
 draft ──confirm──▶ confirmed ──approve──▶ approved ──deliver──▶ delivered
   ▲                  │  │                    │
   └──── any edit ────┘  └─cancel─▶ cancelled ◀── cancel (owner only, no issued bill)
```

| From → To | Who | Conditions | Server stamps |
|---|---|---|---|
| (new) → draft | sales, office, owner | name, phone, town valid | `quoted_at`, number |
| draft → confirmed | sales, office, owner | ≥ 1 line, all lines have qty and rate | `confirmed_at` |
| confirmed → draft | automatic | any edit | — |
| confirmed → approved | sales, office, owner [D35] | customer accepted (tick) | `approved_at`, `approved_by` |
| approved → delivered | sales, office, owner | all per-kg lines weighed | `delivered_at` |
| draft/confirmed → cancelled | sales, office, owner | — | `cancelled_at` |
| approved → cancelled | owner | no issued bill | `cancelled_at` |

Timestamps always come from the server clock; the client never sends them.

What staff see along the way [D35]: `confirmed` (PDF given, 15-day clock running) → `approved`
(green tick; listed in Delivery to-do for packing and loading) → weights entered → bill issued
(bill number shown) → `delivered`. "Ready for delivery" and "billed" are views of an approved
quotation (in the to-do list, has a bill), not extra statuses.

## 4. Editing

- Allowed while there is no **issued bill** (`quotation_locked` otherwise).
- Editing `confirmed` → back to `draft`.
- Editing `approved` → stays approved, `revision + 1`, event `revised` [D15].
- Every save sends the `version` it started from; a mismatch → `409 version_conflict`.
- Every change writes a `quotation_events` row with before/after.

## 5. Bills

- `canGenerateBill`: (kind `quotation` with status `approved`, or kind `direct` with status
  `draft`), no issued bill, every per-kg line has actual weight, request has `checked = true` and
  the current `version`.
- **Direct sale** (kind `direct`, D47): created by "New bill"; no quotation number; never
  confirmed or approved; weights entered on the same screen; on bill issue its status becomes
  `delivered` with the bill time (D48). Bill snapshot has no quotation number.
- Bill number: own series `LE/INV/<YYYY>/<NNN>` [D13], allocated inside the transaction.
- The bill stores a frozen **snapshot** (customer, lines, weights, totals, settings text). Its PDF
  is rendered only from the snapshot.
- An issued bill makes the quotation read-only. Owner cancels with a reason → bill `cancelled`
  (kept), quotation editable again; a new bill gets a new number.
- The bill is an internal bill, not a tax invoice: no tax lines [D12].

## 6. Numbering

- Quotation: `LE/QTN/<YYYY>/<NNN>` as in the owner's template [D36], calendar year, resets on
  1 January; three digits, growing to four after 999.
- Bill: `LE/INV/<YYYY>/<NNN>` as in the invoice template [D13], calendar year, resets on 1 January.
- Numbers allocated with a locked counter row per series and period: no duplicates under
  concurrency; gaps allowed only for deleted quotations.
- Offline drafts show `PROVISIONAL` until synced.

## 7. 15-day auto-delete

- Daily at 02:00 IST: delete quotations with status `draft`, `confirmed` or `cancelled` where
  `quoted_at + 15 days < now()` [D19]. Items and events cascade.
- Never deleted: `approved`, `delivered`, or any quotation with a bill (issued or cancelled).
- "Expires in N days" badge when `N ≤ 3`.
- Each run writes a `job_runs` row with the count deleted.

## 8. Customers

- Phone normalised to `+91XXXXXXXXXX`; must be a 10-digit Indian mobile (starts 6–9).
- Saving a quotation upserts the customer by phone; the quotation keeps a snapshot of name,
  phone and town as they were.

## 9. Enquiries

- Website enquiry: name, phone, town required; products and message optional; max 2,000 chars.
- Rate limit: 5 per IP per hour; Turnstile token required.
- Convert → creates a draft quotation with customer filled, links both ways, status `converted`.
