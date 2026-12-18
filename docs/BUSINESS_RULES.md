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
- `has_estimates = any per_kg line without actual weight`. Shown as "Estimate" on screen and on the bill preview; the quotation PDF does not print it (D59).
- Taxes: rates include all taxes. No GST lines, tax percentages or GSTIN anywhere [D11, D12].

## 3. Quotation statuses

```
 draft ──confirm──▶ confirmed ──approve──▶ approved ──bill issued──▶ billed
   ▲                  │  │                    │  ▲                     │
   └──── any edit ────┘  └─cancel─▶ cancelled ◀┘  └──── bill cancelled ─┘
                                (owner, no bill)
```

| From → To | Who | Conditions | Server stamps |
|---|---|---|---|
| (new) → draft | sales, office, owner | name, phone, town valid | `quoted_at`, number |
| draft → confirmed | sales, office, owner | ≥ 1 line, all lines have qty and rate | `confirmed_at` |
| confirmed → draft | automatic | any edit | — |
| confirmed → approved | sales, office, owner [D35] | customer accepted (tick) | `approved_at`, `approved_by` |
| approved → billed | automatic | its bill is issued | `billed_at` |
| billed → approved | automatic | its bill is cancelled (owner) | — |
| draft/confirmed → cancelled | sales, office, owner | — | `cancelled_at` |
| approved → cancelled | owner | no bill draft or issued bill | `cancelled_at` |

Timestamps always come from the server clock; the client never sends them.

What staff see [D35, D48, D49]: `confirmed` (PDF given, 15-day clock running) → `approved` (green
tick; customer is back) → staff take out the items and make the bill draft from the quotation,
changing lines to match what is taken → bill issued → `billed`. There is no delivery list and no
`delivered` status.

## 4. Editing

- **A confirmed or approved quotation is locked** (`quotation_locked`). Anyone with the quotation edit
  permission may unlock it, edit it and lock it again; every lock and unlock is logged. Confirming and approving
  lock it again. The rules below apply to confirmed and approved quotations while unlocked. See D58.
- Allowed while the quotation has no bill draft or issued bill (`quotation_locked` otherwise).
  Changes made at billing time go into the bill draft, never back into the quotation [D49].
- Editing `confirmed` → back to `draft`.
- Editing `approved` → stays approved, `revision + 1`, event `revised` [D15]. The save still needs at least
  one line and every rate above zero, as confirm does (`400 validation_failed` otherwise). The PDF prints
  "(Edited)" after the number [D41].
- Every save sends the `version` it started from; a mismatch → `409 version_conflict`.
- Every change writes a `quotation_events` row with before/after.

## 5. Bills

- **Bill draft**: made by "Make bill" on an approved quotation (copy of its lines, linked by
  `quotation_id`) or by "New bill" (direct, no quotation, D47). One bill draft or issued bill per
  quotation at a time (`bill_exists`). The draft has its own lines: add, remove, change items,
  quantities, rates and actual weights freely; totals use the same rules as §2 with actual
  weights only [D49].
- `canIssueBill`: bill status `draft`, ≥ 1 line, every per-kg line has an actual weight, request
  has `checked = true` and the current `version`.
- On issue: number allocated, snapshot frozen, PDF stored; a linked quotation becomes `billed`.
- Bill number: own series `LE/B/<NNNN>` [D13], never reset, allocated inside the transaction.
- The bill stores a frozen **snapshot** (customer, lines, weights, totals, settings text). Its PDF
  is rendered only from the snapshot.
- Owner cancels an issued bill with a reason → bill `cancelled` (kept); a linked quotation goes
  back to `approved` and can be billed again; the new bill gets a new number.
- A bill draft can be discarded by its creator or the owner; drafts not issued within 15 days are
  deleted (§7).
- The bill is an internal bill, not a tax invoice: no tax lines [D12].

## 5a. Added items and the star (D62)

A line on a quotation or a bill is either a **catalogue line** (it has a `product_id`) or an **added item**: an item
typed in the editor with "Add new item", or entered by hand as free text without choosing a product. Both are the
same thing. Every line has `item_status`: `approved` or `pending`.

- A catalogue line is `approved`.
- An added item entered by the **owner** goes straight into the catalogue and is `approved`: the server creates a
  catalogue product for it (category "New items", not published on the website) and the line points to it.
- An added item entered by **anyone else** (sales, office) stays only on that quotation or bill, is `pending`, and is
  **not** in the catalogue. A pending line can be quoted, confirmed, approved and billed like any other.
- A **pending line prints a star (★)** after its description on the PDF, and the last page of that PDF carries the note
  "★ = item catalogue mein approved nahi; owner verified item list ke liye bina star." A PDF with no pending line has
  no star and no note.
- Only the **owner approves** a pending line (`items.approve`). Approving creates the catalogue product, points the line
  to it and sets it `approved`; the star goes from the next PDF made. It changes that line only: another quotation that
  has the same text stays pending until the owner approves it there.
- Saving the same line again (same line id) never creates a second product: a stored added item keeps its status
  and its product when the client sends it back unchanged. Editing a pending line leaves it pending.
- A bill takes the status of the quotation line it was made from; the lines of a direct bill follow the same rule by
  who adds them. An issued bill is frozen with the statuses it had at issue; approving later never changes it, and its
  PDF keeps the star. A bill draft's pending line can be approved by the owner.
- The rule is the same for quotations and bills. A line that has `product_id` null but was already stored (for
  example a product deleted later) keeps the status it had.

## 6. Numbering

- Quotation: `LE/QTN/<YYYY>/<NNN>` as in the owner's template [D36], calendar year, resets on
  1 January; three digits, growing to four after 999.
- Bill: `LE/B/<NNNN>` [D13], one series that never resets; four digits, growing to five after 9999.
- The quotation year comes from the IST date of allocation: a number allocated at 23:59 IST on 31 December
  takes that year; one allocated at 00:00 IST on 1 January starts the new year at `001`.
- Numbers allocated with a locked counter row per series and period: no duplicates under
  concurrency; gaps allowed only for deleted quotations.
- Offline drafts show `PROVISIONAL` until synced.

## 7. 15-day auto-delete

- The keep time is 15 days unless the owner changes `auto_delete_days` in Settings (1 to 365) [D60]. "15 days"
  below means that saved number.
- Daily at 02:00 IST: delete quotations with status `draft`, `confirmed` or `cancelled` where
  `quoted_at + 15 days < now()` [D19]. Items and events cascade.
- Never deleted: `approved` or `billed` quotations, or any quotation with a bill.
- Bill drafts older than 15 days (from creation) are deleted; issued and cancelled bills never are.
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
