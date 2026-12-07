# Database

Postgres on Supabase, schema in `packages/db` (Drizzle), versioned SQL migrations. Every
migration PR includes forward and rollback notes. Rules behind the columns: `BUSINESS_RULES.md`.

## Conventions

- Tables plural `snake_case`; PK `id uuid` (client-generated allowed for quotations and items).
- `created_at`, `updated_at timestamptz` on every table (trigger keeps `updated_at`).
- Money `*_paise bigint`, weight `*_grams integer`, dimensions `*_mm integer`. No floats.
- Enums as Postgres enums mirrored in `packages/contracts`.
- RLS **enabled on every table with no policies for `anon`/`authenticated`**: the browser cannot
  read tables directly. The API connects with a server role. (Storage bucket `catalog` is public read.)

## Diagram

```
profiles ─┐
          ├─< quotations >── customers           counters (series, fy, next)
categories ─< products ─< product_variants       settings (one row)
               └─< product_images                job_runs
quotations ─< quotation_items                    push_subscriptions
quotations ─< quotation_events                   enquiries ─< enquiry_items
quotations ─< bills
```

## Tables

**profiles**: `id` (= auth user id), `full_name`, `phone`, `role` (`owner`,`office`,`sales`,
`accountant`), `is_active`.

**categories**: `id, parent_id, name, slug unique, description, image_path, sort_order, is_published`.

**products**: `id, category_id, name, slug unique, description, grade, finish, selling_unit`
(`pcs`,`sheet`,`length`,`kg`,`sqft`,`rft`,`job`), `pricing_basis` (`per_unit`,`per_kg`),
`default_rate_paise null, specs jsonb, is_published, is_active`.

**product_variants**: `id, product_id, label, size_mm, thickness_mm, length_option`
(`12ft`,`20ft`,null), `sheet_width_mm, sheet_length_mm, default_rate_paise, approx_grams_per_unit, sort_order`.

**product_images**: `id, product_id, storage_path, alt_text, sort_order`.

**customers**: `id, name, phone unique, town, address, gstin, notes`.

**quotations**

| Column | Notes |
|---|---|
| id | uuid, may be generated on the device |
| number | unique; `LE/26-27/0001`; null only while never synced |
| revision | int, +1 per edit after approval |
| version | int, +1 per save; optimistic concurrency |
| customer_id, customer_name, customer_phone, customer_town | snapshot |
| status | `draft`,`confirmed`,`approved`,`delivered`,`cancelled` |
| salesperson_id | → profiles |
| subtotal_paise, discount_paise, round_off_paise, total_paise | written by API from `packages/core` |
| has_estimates | bool |
| notes, internal_notes | notes printed; internal never printed |
| enquiry_id | → enquiries |
| quoted_at, confirmed_at, approved_at, delivered_at, cancelled_at | server time |
| approved_by, delivered_by | → profiles |
| client_created_at | device time for offline-created drafts (display only) |

Check constraints: `total_paise = subtotal_paise - discount_paise + round_off_paise`;
`approved_at is not null` when status in (`approved`,`delivered`).

**quotation_items**: `id, quotation_id, position, product_id null, variant_id null, description,
unit, quantity numeric(12,3), length_option, sheet_width_mm, sheet_length_mm, thickness_mm,
pricing_basis, rate_paise, estimated_grams, actual_grams, amount_paise, is_estimate, is_loaded, note`.

**quotation_events** (insert-only, trigger refuses update/delete except cascade): `id,
quotation_id, actor_id, type` (`created`,`edited`,`confirmed`,`approved`,`revised`,
`weights_entered`,`billed`,`bill_cancelled`,`delivered`,`cancelled`,`pdf_generated`),
`payload jsonb, created_at`.

**bills**: `id, quotation_id, number unique, status` (`issued`,`cancelled`), `snapshot jsonb,
total_paise, checked_confirmed bool (must be true), issued_at, issued_by, cancelled_at,
cancelled_by, cancel_reason`. Partial unique index: one `issued` bill per quotation. A quotation
with any bill is excluded from the purge.

**counters**: `series` (`quotation`,`bill`), `fy`, `next_value`; row-locked on allocation.

**enquiries**: `id, name, phone, town, email, message, status` (`new`,`contacted`,`converted`,
`closed`), `assigned_to, staff_notes, quotation_id, ip_hash, read_at, created_at`.
**enquiry_items**: `id, enquiry_id, product_id null, text, quantity_note`.

**settings** (one row): company name, address, phones, GSTIN, quotation terms, bill terms,
auto-delete days (15), logo path.

**push_subscriptions**: `id, profile_id, endpoint unique, p256dh, auth, device_label`.

**job_runs**: `id, job, started_at, finished_at, rows_affected, error`.

## Jobs

| Job | Schedule (IST) | SQL |
|---|---|---|
| `purge_unapproved_quotations` | daily 02:00 | delete per `BUSINESS_RULES.md` §7, log to `job_runs` |
| weekly export | Sunday 03:00 | API route called by cron: CSV of approved/delivered quotations and bills to a private bucket |

## Seed (local and preview only)

One user per role, settings row, categories from `PRODUCT_CATALOG.md`, about 30 synthetic
products, quotations in every status including one 16 days old (for the purge test), one bill.
