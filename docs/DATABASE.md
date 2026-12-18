# Database

PostgreSQL 16. Models in `backend/app/models` (SQLAlchemy 2.x), migrations in
`backend/alembic/versions` (Alembic). Every migration has a working `downgrade()` and forward and
rollback notes in the branch report. Rules behind the columns: `BUSINESS_RULES.md`.

## Conventions

- Tables plural `snake_case`; PK `id uuid` (client-generated allowed for quotations and items).
- `created_at`, `updated_at timestamptz` on every table; all connections run in UTC.
- Constraint names follow one naming convention (set on the SQLAlchemy `MetaData`) so Alembic
  migrations are stable.
- Money `*_paise bigint`, weight `*_grams integer`, dimensions `*_mm integer`. No floats.
- Enums as Postgres enums mirrored in Python `enum` classes (and in `docs/openapi.json`).
- The database is reachable only from the API and worker (private network); the browser never
  connects to it. Exports in S3 live in a private
  bucket.

## Diagram

```
users ─┐ sessions
          ├─< quotations >── customers           counters (series, period, next)
categories ─< products ─< product_variants       settings (one row)
                                                 job_runs
quotations ─< quotation_items                    push_subscriptions
quotations ─< quotation_events                   enquiries ─< enquiry_items
quotations ─< bills
```

## Tables

**users**: `id, email unique, password_hash` (Argon2), `full_name, phone, role` (`owner`,`office`,
`sales`,`accountant`), `is_active, must_change_password` (true for a temporary or reset password),
`failed_login_count, locked_until, last_login_at, created_at, updated_at`.

**sessions**: `id, user_id, token_hash, csrf_hash` (HMAC hashes only), `created_at, expires_at,
last_seen_at, user_agent`. Deleting a session signs that device out.

**categories**: `id, parent_id, name, slug unique, description, sort_order, is_published, edited, edited_at, edited_by`.

**products**: `id, category_id, name, slug unique, description, grade, finish, selling_unit`
(`pcs`,`sheet`,`length`,`kg`,`sqft`,`rft`,`job`), `pricing_basis` (`per_unit`,`per_kg`),
`default_rate_paise null, specs jsonb, is_published, is_active, edited, edited_at, edited_by`.

**product_variants**: `id, product_id, label, size_mm numeric(7,2), thickness_mm numeric(7,2), length_option`
(`12ft`,`20ft`,null), `sheet_width_mm, sheet_length_mm, default_rate_paise, approx_grams_per_unit, sort_order, edited, edited_at, edited_by`.

On these three tables `edited` is true exactly when `edited_at` is set (check constraint); `edited_by` points at `users` and becomes null if the user is deleted. A category with children cannot be deleted (RESTRICT); variants go with their product (CASCADE). There are no product images (D57).

**customers**: `id, name, phone unique, town, address, notes` (no GSTIN, D11).

**quotations**

| Column | Notes |
|---|---|
| id | uuid, may be generated on the device |
| number | unique; `LE/QTN/2026/001` (D36); null only while never synced |
| revision | int, +1 per edit after approval |
| version | int, +1 per save; optimistic concurrency |
| customer_id, customer_name, customer_phone, customer_town, customer_address | snapshot |
| status | `draft`,`confirmed`,`approved`,`billed`,`cancelled` |
| salesperson_id | → users |
| subtotal_paise, discount_paise, round_off, round_off_paise, total_paise | written by the API from `backend/app/domain`; `round_off` is the switch |
| has_estimates | bool |
| notes, internal_notes | notes printed; internal never printed |
| enquiry_id | → enquiries |
| quoted_at, confirmed_at, approved_at, billed_at, cancelled_at | server time |
| approved_by | → users |
| locked, locks_by_default | the edit lock of a confirmed or approved quotation (D58), and what confirming and approving set it to |
| client_created_at | device time for offline-created drafts (display only) |
| edited, edited_at, edited_by | set when a save changes the content (D56) |

Check constraints: `total_paise = subtotal_paise - discount_paise + round_off_paise`;
`approved_at is not null` when status in (`approved`,`billed`); `edited` agrees with `edited_at`.
`number` is allocated at the first save, so it is never null on the server. `enquiry_id` arrives in A7.

**quotation_items**: `id, quotation_id, position, product_id null, variant_id null` (both set null if the catalog
row is deleted), `description, size_label` (the size's label as quoted),
`unit, quantity numeric(12,3), length_option, sheet_width_mm, sheet_length_mm, thickness_mm,
pricing_basis, rate_paise, estimated_grams, amount_paise, is_estimate, note, item_status` (`approved` or
`pending`, D62; migration 0009; actual weights live on bill lines, D49).

**quotation_events** (insert-only: a trigger refuses UPDATE; rows go only with their quotation): `id,
quotation_id, actor_id, type` (`created`,`edited`,`confirmed`,`approved`,`revised`,
`billed`,`bill_cancelled`,`cancelled`,`pdf_generated`,`locked`,`unlocked`),
`payload jsonb, created_at`.

**bills**: `id, quotation_id null` (null for a direct bill, D47), `number unique null` (set at
issue), `status` (`draft`,`issued`,`cancelled`), `version, customer_id, customer_name,
customer_phone, customer_town, subtotal_paise, discount_paise, round_off_paise, total_paise,
created_by, created_at, checked_confirmed bool, issued_at, issued_by, snapshot jsonb` (frozen at
issue), `pdf_key` (S3 key of the stored PDF), `cancelled_at, cancelled_by, cancel_reason`. Partial
unique index: one `draft` or `issued` bill per quotation. A quotation with any bill is excluded
from the purge; bill drafts older than the keep days (15 by default, `settings.auto_delete_days`) are purged.
The bill `snapshot.company` also stores the four print switches as they were at issue (old snapshots without
them print everything).

**bill_items**: `id, bill_id, position, product_id null, variant_id null, description, size_label null, unit,
quantity numeric(12,3), length_option, sheet_width_mm, sheet_length_mm, thickness_mm,
pricing_basis, rate_paise, actual_grams, amount_paise, note, item_status` (as on quotation lines, D62). Copied from the quotation's lines
by "Make bill", then freely edited until issue (D49).

**bill_events** (insert-only): `id, bill_id, actor_id, type` (`created`,`edited`,`weights_entered`,
`issued`,`cancelled`,`discarded`), `payload jsonb, created_at`.

**counters**: `series` (`quotation`,`bill`), `period` (calendar year such as `2026` for quotations, D36; `0` for bills, whose one series never resets, D13), `next_value`; row-locked on allocation.

**enquiries**: `id, name, phone, town, email, message, status` (`new`,`contacted`,`converted`,
`closed`), `assigned_to, staff_notes, quotation_id, ip_hash, read_at, created_at`.
**enquiry_items**: `id, enquiry_id, product_id null, text, quantity_note`.

**settings** (one row, `id` always 1; migration 0007 seeds it with the company details and terms printed today): company name, address, phones, quotation terms, bill terms,
auto-delete days (`auto_delete_days`, default 15, check 1 to 365; migration 0008), four print switches
`show_company_name`, `show_address`, `show_phone`, `show_email` (boolean, default true; migration 0008; they
choose which fixed company details the PDFs print, D60), logo path, `updated_at`, `updated_by`.

**push_subscriptions**: `id, user_id, endpoint unique, p256dh, auth, device_label`.

**job_runs**: `id, job, started_at, finished_at, rows_affected, error` (index on `job, started_at`; a failed run has `error` and no `rows_affected`).

## Jobs (Procrastinate, in `backend/app/workers`)

| Task | Schedule (IST) | What |
|---|---|---|
| `purge_unapproved_quotations` | periodic, daily 02:00 IST (cron `30 20 * * *` in UTC) | delete per `BUSINESS_RULES.md` §7 in one transaction; write a `job_runs` row |
| `weekly_export` | periodic, Sunday 03:00 | CSV of approved/billed quotations and issued bills to the private S3 bucket |
| `notify_new_enquiry` | on enquiry insert | Web Push to owner and office subscriptions |
| `rebuild_website` | on catalog publish change (debounced) | trigger the website's pre-render build hook (D32) |

Procrastinate keeps its own tables in the same database (installed by its migration, applied through
Alembic). Tasks are idempotent: running one twice gives the same result.

## Seed (local and preview only)

`backend/scripts/seed.py`: one user per role (synthetic emails, development password from env),
settings row, categories from `PRODUCT_CATALOG.md`, the dummy catalog, quotations in every status including one 16 days old (for the purge test), one bill.

### Demo quotations and bills

`backend/scripts/seed_demo.py` adds synthetic quotations and bills through the real API (local and test only; it refuses staging and production). Issuing a bill stores its PDF, so run it where Pango exists, in a throwaway container with the repo mounted (Compose stack running; add `-e DATABASE_URL=...` for another database):

```powershell
docker run --rm --network lakshmi_default -v "${PWD}:/repo" -w /repo/backend -e UV_PROJECT_ENVIRONMENT=/tmp/venv -e DATABASE_URL=postgresql+asyncpg://lakshmi:lakshmi@db:5432/lakshmi -e S3_ENDPOINT_URL=http://s3:8333 -e S3_ACCESS_KEY_ID=local -e S3_SECRET_ACCESS_KEY=local --entrypoint sh lakshmi-api -c "uv sync -q; /tmp/venv/bin/python scripts/seed_demo.py"
```

It makes 7 quotations (draft, confirmed, approved, billed, approved with a bill draft, one whose bill was cancelled, and a draft whose 15 days started 16 days ago for the auto-delete), and bills (2 issued, 1 cancelled, 2 drafts, 2 of them direct). Customers are fake (`+91 98765 010xx`) and every line starts with SAMPLE. It signs in as its own user `demo-seeder@example.test` (owner, new random password every run, never shown). Run it twice and nothing is added. If a run stopped halfway, delete the quotations and customers with phone `+91987650100x` first.
