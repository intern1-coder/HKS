# Test cases: Phase A (backend)

Format and rules: `tests/README.md`. Money in paise, weight in grams. All start as `Not run`.
Seed users: `owner@example.test`, `sales@example.test`, `office@example.test`,
`accountant@example.test`. Integration tests run against Docker PostgreSQL (`lakshmi_test`) and MinIO.

## A0 Contract and mocks
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A0-01 | — | int | With `MOCK_API=true`, call every endpoint; validate each response against `docs/openapi.json` | all valid | Not run | |
| A0-02 | — | unit | Every endpoint in `docs/API.md` exists in `docs/openapi.json`; `export_openapi.py --check` | match; schema up to date | Not run | |
| A0-04 | — | unit | Golden rule cases in `tests/fixtures/rules/*.json` load and validate | valid JSON, exact paise/grams | Not run | |
| A0-03 | — | unit | Mock error responses | all match `{error:{code,message,details}}` | Not run | |

## A1 Skeleton
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A1-01 | — | int | GET `/api/health` | 200 `{ok:true,time}`; no DB query | Not run | |
| A1-02 | — | int | Migrate up, down, up on local DB | all succeed; schema identical | Not run | |
| A1-03 | NFR-05 | manual | Check `infra/docker-compose.yml` and staging firewall | PostgreSQL and MinIO admin ports not exposed publicly | Not run | |
| A1-04 | — | int | Tests started with a `DATABASE_URL` not ending in `_test` | refuse to run | Not run | |

## A2 Auth, roles, users
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A2-01 | FR-01 | int | GET `/api/me` without session cookie | 401 `unauthenticated` | Not run | |
| A2-07 | FR-01 | int | POST login wrong password 5 times, then right password | 401 ×5 (same message as unknown email), then 423 `account_locked` | Not run | |
| A2-08 | FR-01 | int | State-changing request without `X-CSRF-Token` | 403 `csrf_failed` | Not run | |
| A2-09 | FR-01 | int | Login | cookie HTTP-only, Secure, SameSite=Lax; DB stores only token hashes; password stored as Argon2 | Not run | |
| A2-02 | FR-01 | int | GET `/api/me` as sales | 200, role `sales`, permission list per SECURITY.md | Not run | |
| A2-03 | FR-02 | int | POST `/api/users` as sales | 403 `forbidden_role`, `details.permission = users.manage` | Not run | |
| A2-04 | FR-02 | int | Owner deactivates sales; sales calls `/api/me` | 401 | Not run | |
| A2-05 | FR-02 | int | Owner deactivates the only owner (self) | 409, refused | Not run | |
| A2-06 | — | unit | Permission matrix in `backend/app/domain/permissions.py` vs SECURITY.md table | identical for all 4 roles | Not run | |

## A3 Catalog
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A3-01 | FR-10 | int | Office creates category + product with variant | 201; listed in `/api/products?category=` | Not run | |
| A3-02 | FR-10 | int | Sales creates a product | 403 | Not run | |
| A3-03 | FR-11 | int | Upload a 4000 px JPEG to a product | stored in MinIO resized to max 1600 px; image listed with its key | Not run | |
| A3-04 | FR-14 | int | GET `/api/public/catalog` | only published items; no `rate` fields at all | Not run | |
| A3-05 | FR-13 | int | Search `q=1.5` | variants with 1.5" returned | Not run | |
| A3-06 | — | int | Seed | categories match `PRODUCT_CATALOG.md` | Not run | |

## A4 Quotations
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A4-01 | FR-23 | unit | `parseKgGm`: "12.345", "12.3", "12", "12.3456", "-1" | 12345, 12300, 12000, error, error | Not run | |
| A4-02 | FR-24 | unit | per_unit: 24 × 8500 | 204000 | Not run | |
| A4-03 | FR-24 | unit | per_kg: 182500 g × 24500 /1000 | 4471250, is_estimate true (estimated weight) | Not run | |
| A4-04 | FR-24 | unit | per_kg with actual 180250 g | 4416125, is_estimate false | Not run | |
| A4-05 | FR-25 | unit | subtotal 6195125, discount 50000, round off on | round_off −25, total 6145100 | Not run | |
| A4-06 | FR-24 | unit | Rounding: 3 pcs × 3333 paise; 1 g × 1 paise/kg | 9999; 0 (half-up per line) | Not run | |
| A4-07 | FR-20 | int | PUT quotation with phone "98765 43210" | customer phone `+919876543210`; missing town → 400 | Not run | |
| A4-08 | FR-21 | int | PUT new quotation | number `LE/QTN/2026/001` format (D36); `quoted_at` server time; salesperson = caller | Not run | |
| A4-09 | FR-21 | int | 20 parallel creates | 20 distinct consecutive numbers | Not run | |
| A4-10 | FR-24 | int | PUT with client-sent `amount_paise` / `total_paise` wrong | ignored; server values returned | Not run | |
| A4-11 | FR-31 | int | Confirm draft with 0 lines | 409 `invalid_transition` | Not run | |
| A4-12 | FR-31 | int | Confirm valid draft | status confirmed, `confirmed_at` set, event logged | Not run | |
| A4-13 | FR-51 | int | Edit confirmed | status draft, version +1 | Not run | |
| A4-14 | FR-60 | int | Approve as sales | `approved_at` = server now (±2 s), `approved_by` set; client-sent time ignored | Not run | |
| A4-15 | FR-60 | int | Approve as accountant | 403 `forbidden_role` | Not run | |
| A4-25 | FR-60 | int | Approve as office; approve a draft | office: 200, approved (D35); draft: 409 `invalid_transition` | Not run | |
| A4-16 | FR-52 | int | Edit approved | stays approved, revision 1, event `revised` with before/after | Not run | |
| A4-17 | FR-53 | int | GET events after A4-12…16 | one event per action in order | Not run | |
| A4-18 | FR-113 | int | PUT with stale version | 409 `version_conflict`, `details.server` present | Not run | |
| A4-19 | FR-112 | int | Same PUT (same id, same version) sent 3 times | one quotation, one number | Not run | |
| A4-20 | FR-80 | int | List with status, date, salesperson, town filters and `q` by phone/number | correct subsets, paginated | Not run | |
| A4-21 | FR-61 | int | GET `/api/deliveries` | only approved, oldest approval first | Not run | |
| A4-22 | FR-42 | int | Quotation payload | has no image fields | Not run | |
| A4-23 | — | int | Accountant PUT quotation | 403 | Not run | |
| A4-24 | FR-24 | int | Quotation, customer, settings and bill snapshot payloads | no GST, GSTIN, HSN or tax-percentage fields (D11, D12) | Not run | |
| A4-26 | FR-40 | int | Render fixture `tests/fixtures/pdf/quotation-6-lines.json` (the one-page template's dummy data) in the API image | 200 `application/pdf`; A4 portrait; exactly 1 page; fonts Carlito/Tinos embedded | Not run | |
| A4-27 | FR-41 | int | Extract text of A4-26 | in order: name box with only "Lakshmi Enterprises" (the phrase "Stainless Steel and HPL Sheets" appears nowhere), QUOTATION, customer block, Quotation No `LE/QTN/2026/001`, date `07 December 2026`, Quoted by, Office Contact, 6 rows with exact rates/amounts, Sub Total `₹ 63,765.00`, TOTAL `₹ 63,765.00`, Note, Terms, footer phone/address/email | Not run | |
| A4-28 | FR-41 | int | Render `quotation-18-lines.json` (two-page template data) | exactly 2 pages; page 1 rows 01–12, page 2 rows 13–18; header, customer block, quoted-by strip, table header and footer on both pages; totals, note and terms only on page 2; TOTAL `₹ 1,18,695.00`; "Page 1 of 2" / "Page 2 of 2" in the bottom band (D42); A4-26 shows no page number | Not run | |
| A4-29 | FR-41 | int | 7, 8 and 13 lines; one line with a 3-line description | no row split across pages; totals, note and terms never separated; page count matches the flow rule | Not run | |
| A4-30 | FR-42 | int | `pdfimages -list` on every rendered PDF | 0 raster images | Not run | |
| A4-31 | FR-24 | int | Text of every rendered PDF | no "GST", "GSTIN", "HSN", "CGST", "SGST", "IGST" or "%" tax wording (D11) | Not run | |
| A4-32 | NFR-04 | int | Compare PDF totals with GET `/quotations/{id}` | identical to the paisa; discount and round-off rows shown only when not zero | Not run | |
| A4-33 | FR-32 | int | GET `/quotations/{id}/pdf` for a draft; as accountant for a confirmed one | draft: 409 `pdf_not_available`; accountant: 200 | Not run | |
| A4-34 | FR-41 | int | Per-kg line not weighed, then weighed `180.250 kg` | Qty shows estimated kg, then `180.250`; unit `kg`; no count of lengths (D37) | Not run | |
| A4-35 | NFR-03 | int | Render a 40-line quotation | under 2 s on the staging server | Not run | |

## A5 Delivery and bills
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A5-01 | FR-63 | int | PUT weights 180250 g on pipe line | amount 4416125; totals recomputed; event `weights_entered` | Not run | |
| A5-02 | FR-64 | int | Deliver with an unweighed per-kg line | 409 `weights_missing`, `details.item_ids` | Not run | |
| A5-03 | FR-64 | int | Deliver after weighing | delivered, `delivered_at` server time | Not run | |
| A5-04 | FR-70 | int | Bill on draft / confirmed | 409 `invalid_transition` | Not run | |
| A5-05 | FR-71 | int | Bill without `checked:true` | 409 `not_checked` | Not run | |
| A5-06 | FR-72 | int | Bill with unweighed pipe line | 409 `weights_missing` | Not run | |
| A5-07 | FR-73 | int | Bill valid | number `LE/INV/2026/001` (D13), snapshot equals quotation, `issued_at` server time | Not run | |
| A5-08 | FR-73 | int | Second bill on same quotation | 409 `bill_exists` | Not run | |
| A5-09 | FR-74 | int | Edit quotation with issued bill | 409 `quotation_locked` | Not run | |
| A5-10 | FR-74 | int | Sales cancels bill | 403; owner with reason → cancelled, quotation editable | Not run | |
| A5-11 | FR-73 | int | Change product name after billing | bill snapshot unchanged | Not run | |
| A5-12 | FR-73 | int | Bill with stale version | 409 `version_conflict` | Not run | |
| A5-13 | FR-75 | int | Issue a bill; GET `/bills/{id}/pdf` twice; then edit a product name | PDF stored at `pdf_key`; both downloads byte-identical; still identical after the product edit | Not run | |
| A5-15 | FR-75 | int | Render fixture `tests/fixtures/pdf/bill-6-lines.json` (one-page invoice data) | 1 page; text in order: Lakshmi Enterprises, address, phone, LE monogram, Billed To, customer, Invoice No. `LE/INV/2026/001`, Invoice Date `07 December 2026`, 6 rows, Subtotal and Total `₹ 63,765.00`, "Rupees Sixty-Three Thousand Seven Hundred Sixty-Five Only", Thank You!, contact row; no "Stainless Steel and HPL Sheets" | Not run | |
| A5-16 | FR-75 | int | Render `bill-24-lines.json` (two-page invoice data) | 2 pages; rows 01–18 then 19–24; header, billed-to block, table header, INVOICE side title and contact row on both pages; totals, words and Thank You! only on page 2; Total `₹ 1,31,275.00` (Indian grouping); words "Rupees One Lakh Thirty-One Thousand Two Hundred Seventy-Five Only"; "Page 1 of 2" | Not run | |
| A5-17 | FR-72 | int | Bill with weighed pipe `180.250 kg` | Qty `180.250`, amount from actual weight; no "estimate" or weighing note anywhere | Not run | |
| A5-18 | FR-75 | int | Text and images of every bill PDF | no "GST", "GSTIN", "HSN", "CGST", "SGST", "IGST" or tax %; `pdfimages` lists 0 images | Not run | |
| A5-19 | FR-74 | int | Cancel a bill, download its PDF | same layout with a light-grey "CANCELLED" watermark; the original stored file is kept | Not run | |
| A5-20 | NFR-08 | unit | Amount in words for 0.50, 1,00,000.00, 12,34,567.89 and 1,00,00,000.00 rupees | "Rupees Zero and Fifty Paise Only"; "Rupees One Lakh Only"; "Rupees Twelve Lakh Thirty-Four Thousand Five Hundred Sixty-Seven and Eighty-Nine Paise Only"; "Rupees One Crore Only" | Not run | |
| A5-21 | FR-76 | int | PUT `kind: direct` as sales; as accountant | sales: created, number null, status draft; accountant: 403 | Not run | |
| A5-22 | FR-76 | int | Confirm or approve a direct sale | 409 `invalid_transition` | Not run | |
| A5-23 | FR-77 | int | Bill a direct sale with an unweighed pipe line; without `checked` | 409 `weights_missing`; 409 `not_checked` | Not run | |
| A5-24 | FR-77/79 | int | Bill a weighed, checked direct sale | bill `LE/INV/…` from the same series as quotation bills; snapshot has no quotation number; status `delivered` with bill time (D48) | Not run | |
| A5-25 | FR-78 | int | GET `/quotations`; GET `/bills?source=direct`; purge after 16 days | direct sale absent from quotations list; listed under direct bills; unbilled direct draft deleted, billed one kept | Not run | |
| A5-26 | FR-75 | int | Text of a bill PDF from a quotation and of a direct bill PDF | "Quotation No. LE/QTN/…" under Invoice Date on the first; no Quotation No. line on the direct bill; contact row on every page, Thank You! only on the last (D45) | Not run | |
| A5-14 | FR-62 | int | GET `/quotations/{id}/loading-slip.pdf` for approved; for confirmed | approved: no prices or amounts, 0 images; confirmed: 409 `pdf_not_available` | Not run | |

## A6 Jobs, dashboard, settings
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A6-01 | FR-85 | int | Seed drafts 16 d and 14 d old, confirmed 16 d, cancelled 16 d; run the `purge_unapproved_quotations` task | 16-day draft, confirmed, cancelled deleted; 14-day kept; `job_runs` count 3 | Not run | |
| A6-02 | FR-86 | int | Approved 30 d, delivered 30 d, cancelled-bill quotation 30 d; run purge | none deleted | Not run | |
| A6-06 | FR-85 | int | Run the purge task twice | second run deletes 0; no error | Not run | |
| A6-03 | FR-87 | unit | `daysUntilExpiry` at 12, 13, 15, 16 days | 3, 2, 0, expired | Not run | |
| A6-04 | — | int | GET `/api/dashboard` | counts match seed | Not run | |
| A6-05 | — | int | PATCH settings as sales | 403; as owner → saved | Not run | |

## A7 Enquiries, push, exports
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A7-01 | FR-105 | int | POST `/api/public/enquiries` with valid mocked Turnstile | 201; enquiry `new` | Not run | |
| A7-02 | FR-105 | int | No/invalid Turnstile token | 400 | Not run | |
| A7-03 | FR-105 | int | 6 posts from one IP within an hour | 6th → 429 `rate_limited` | Not run | |
| A7-04 | FR-92 | int | New enquiry, run `notify_new_enquiry` with mocked push service | push sent to owner and office subscriptions only | Not run | |
| A7-05 | FR-91 | int | Convert enquiry | draft quotation with name/phone/town; enquiry `converted` and linked | Not run | |
| A7-06 | NFR-06 | int | CSV export as accountant | rupees with 2 decimals, approved/delivered only | Not run | |

## A8 Sync hardening
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A8-01 | FR-112 | int | Replay 5 outbox saves out of order | final state = latest version; no duplicates | Not run | |
| A8-02 | FR-113 | int | Offline edit vs online edit of same draft | one 409 conflict; no silent overwrite | Not run | |
| A8-03 | FR-110 | int | `/api/health` p95 over 100 calls locally | < 100 ms | Not run | |
