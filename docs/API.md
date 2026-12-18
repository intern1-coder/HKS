# API contract

The contract between backend (Phase A) and the front ends (Phases B, C). Built first (milestone
A0): FastAPI with every endpoint below stubbed behind `MOCK_API=true` (realistic synthetic data,
real error shapes), and the OpenAPI schema exported to `docs/openapi.json` (CI checks it is up to
date). The front ends generate their typed client from that file. **Any change here goes in the
same branch as the regenerated `docs/openapi.json`.**

## Conventions

- One API (`https://api.<domain>/api`) for both front ends; CORS allows only the staff and
  website origins.
- JSON only. Money as integer paise, weight as integer grams, times as ISO-8601 UTC strings, ids as
  UUIDs, phones as `+91XXXXXXXXXX`. Quantities and millimetre sizes are **decimal strings**
  (`"12.345"` kg, `"1.2"` mm: at most 3 and 2 decimals), so no float is ever sent. Sheet width and
  length are whole millimetres. Money is at most 10^12 paise and weight at most 10^9 grams (safe as JavaScript
  numbers). Quantities of `pcs`, `sheet` and `length` are whole numbers of at least 1; the other units are above zero.
- Auth: session cookie `lakshmi_session` (HTTP-only, SameSite=Lax, and Secure wherever the site is served over
  HTTPS: `COOKIE_SECURE=true`; off for local HTTP, D54) set by `POST /api/auth/login`,
  which also returns the CSRF token; every state-changing request sends it in the `X-CSRF-Token` header. Every route names **one
  permission** (`SECURITY.md`), checked before validation and before any side effect.
- Lists: `?page=1&page_size=25` → `{ items, page, page_size, total }`.
- Writes that may be retried (offline outbox) are idempotent by client-generated `id`.
- Error shape, always:

```json
{ "error": { "code": "version_conflict", "message": "Quotation changed on another device", "details": {} } }
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `validation_failed` | Pydantic validation; `details.fields` lists problems as `{field, message}` (FastAPI's 422 is mapped to this shape) |
| 401 | `unauthenticated` | missing/expired session, inactive user, wrong email or password (same message for both) |
| 403 | `csrf_failed` | missing or wrong CSRF token |
| 423 | `account_locked` | 5 failed logins, locked 15 minutes; `details.locked_until` |
| 403 | `password_change_required` | the account still has a temporary password; only `POST /auth/change-password`, `POST /auth/logout` and `GET /me` work until it is changed (checked after the session and CSRF, before the permission) |
| 403 | `forbidden_role` | role lacks the route's permission; `details.permission` |
| 404 | `not_found` | |
| 409 | `version_conflict` | stale `version` on save; `details.server` holds the current quotation |
| 409 | `in_use` | delete a category that still has products or sub-categories; `details.products` and `details.children` are the counts |
| 409 | `invalid_transition` | status change not allowed (`BUSINESS_RULES.md` §3); `details.from`, `details.to` |
| 409 | `weights_missing` | issuing a bill with unweighed per-kg lines; `details.item_ids` |
| 409 | `quotation_locked` | change a locked quotation (see "Quotations"), or edit/cancel one that has a bill draft or issued bill |
| 409 | `bill_exists` | Make bill when the quotation already has a bill draft or issued bill; `details.bill_id` |
| 409 | `owner_protected` | user change refused: the owner deactivating their own account (`details.reason` `self`) or a change that would leave no active owner (`details.reason` `last_owner`) |
| 409 | `not_checked` | bill request without `checked: true` |
| 409 | `pdf_not_available` | quotation PDF before `confirmed`, or bill PDF before issue |
| 429 | `rate_limited` | enquiry form; `details.retry_after_seconds` |

## Schemas and typed client

Request and response bodies are defined by the app's Pydantic models and published in
`docs/openapi.json` (generated, never edited by hand; `scripts/export_openapi.py --check` fails when it
is stale). The front ends use the typed client in `frontend/shared/src/api` (`npm run generate:api`,
`npm run check:api`). Creates answer 201, deletes and logout 204, files are `attachment` downloads.
Every route carries its permission as `x-permission` in the schema. Pages are `{ items, page, page_size, total }`.

Millimetre sizes (D55): the dummy catalog has 1.2 mm sheets and 19.05 mm pipes, so `size_mm` and `thickness_mm` travel as
decimal strings with at most 2 decimals and are stored as `numeric(7,2)` (A3). They come back without trailing zeros
(`"1.2"`, `"19.05"`, `"50"`). Sheet width and length are whole millimetres.

## Editing the catalog (D56)

Every signed-in user may edit. Send only the fields to change.

- A real change sets `edited` true, `edited_at` (UTC) and `edited_by` (user id) on that row only (editing a size does not
  flag its product). Categories, products and variants return all three; the public catalog never does.
- Values equal to the stored ones change nothing and are not an edit. An empty body `{}` is 400 `validation_failed` naming `body`.
- `null` clears a product's `grade`, `finish` or `default_rate_paise`, and a variant's `size_mm`, `thickness_mm`,
  `length_option`, sheet sizes, rate or grams. On any other field `null` changes nothing.
- A variant edit must still fit its product's unit and pricing, and its label stays unique within the product. A change of
  `selling_unit` or `pricing_basis` is refused (400 naming the field) while a variant would no longer fit.
- A variant of another product is 404 `not_found`. Slugs are not editable. Variants cannot yet be added or removed on their own.

## Quotations (A4)

`PUT /quotations/{id}` creates (201) or updates (200). The client chooses the id and the line ids.

- **Inputs only.** The server computes line amounts (half up to the paisa, once per line), `subtotal_paise`,
  `round_off_paise`, `total_paise` and `has_estimates`. If a client sends them, they are ignored. Money and
  `estimated_grams` are whole JSON numbers.
- **Customer.** Name (1 to 120), town (1 to 80) and phone are required. The phone may carry spaces, hyphens, `0`,
  `91` or `+91`; it is stored as `+91XXXXXXXXXX`. Saving upserts the customer by phone (an omitted address keeps the
  customer's old one); the quotation keeps its own snapshot.
- **Lines** (at most 200). With `variant_id`, send `product_id` too: `unit` and `pricing_basis` must match the
  product, and sizes may be left out (they are filled from the catalog) or must match it; `size_label` is the size's
  label. A line already stored with the same product and size stays as quoted when the catalog changes later. An
  inactive product cannot be added. Without `product_id` the line is free text.
- A free-text `sheet` line needs `sheet_width_mm`, `sheet_length_mm` and `thickness_mm`.
- A `length` line needs `length_option`; no other unit takes it. `sqft`, `rft` and `job` take at most 2 decimals.
- **Weight.** Only per-kg lines take `estimated_grams`. For unit `kg` it is the quantity (leave it out). A per-kg
  line is always an estimate on a quotation (actual weights are on the bill, D49); with no weight its amount is 0.
- A rate of 0 means "not priced yet": the draft saves, confirm refuses it.
- `discount_paise` cannot exceed the subtotal. `round_off: true` rounds the total to the nearest rupee.
- **Idempotent.** Sending what is already stored returns the quotation unchanged (200), whatever its status or the
  `version` sent. Any other save needs the current `version`, else 409 `version_conflict` with `details.server`.
  A `version` for an id that does not exist is 404.
- **Edit lock (D58).** `locked` is true while a change would be refused with 409 `quotation_locked`
  (`details.status`): always for `billed` and `cancelled`, and for `confirmed` and `approved` while their lock is on.
  Drafts are never locked. `POST /quotations/{id}/lock` with `{ "locked": false }` or `{ "locked": true }`
  (`quotations.edit`) unlocks or locks a confirmed or approved quotation: it adds 1 to `version` and writes an
  `unlocked` or `locked` event. Sending the state it already has changes nothing. On a draft it is 409
  `invalid_transition`, on a billed or cancelled one 409 `quotation_locked`. While unlocked, editing a `confirmed`
  quotation returns it to `draft` and editing an `approved` one keeps its approval with `revision` + 1 (FR-51,
  FR-52); that save is 400 `validation_failed` if it leaves no lines (`items`) or a line with rate 0
  (`items.N.rate_paise`). Confirming and approving lock it again. `QUOTATION_EDIT_LOCK` (default `true`) is only the default of
  quotations made from then on: with `false` they are not locked.
- **Edited mark (D56).** A change made by saving sets `edited`, `edited_at` and `edited_by`. Confirm, approve and
  cancel are not edits. Saving and the status changes still need the permissions below (accountants read only).
- **Status.** `confirm` (draft only) needs at least one line and a rate above 0 on every line, else 409
  `invalid_transition` with `details.reason` `no_lines` or `unpriced_lines`. `approve` (confirmed only) takes no
  body and stamps `approved_at` and `approved_by`. `cancel` takes an optional `reason`. Each change adds 1 to
  `version` and writes one event; downloading the PDF writes `pdf_generated`. The PDF is available for
  `confirmed`, `approved` and `billed` quotations.
- **List.** Newest first; `from` and `to` are IST dates, both included; `town` matches the whole name, any case;
  `q` searches number, name and phone, with `%` and `_` literal. Rows carry `approved_at`, `bill_number` (null
  until A5) and the edited mark.

## Bills (A5)

Bills are internal, not GST invoices: rates include all taxes and there are no tax lines (D12).

- **Make bill** (`POST /quotations/{id}/bill`) copies the lines of an `approved` quotation into a new draft, with its
  discount and round off. Nothing is weighed yet, so per-kg lines are 0. 409 `bill_exists` (with `details.bill_id`)
  or `invalid_transition`.
- **Save** (`PUT /bills/{id}`) takes inputs only; the server computes every amount. Per-kg lines take `actual_grams`
  (above 0); per-unit lines must not. A discount above the subtotal is refused once every weight is in; until then the
  total is 0. Sending what is stored returns it unchanged; any other change needs the current `version`
  (409 `version_conflict` with `details.server`). Only a draft can be saved. A bill made from a quotation keeps that
  quotation's customer (400 `validation_failed` on `customer`).
- **Issue** (`POST /bills/{id}/issue`) needs `version` and `checked: true` (else 409 `not_checked`), at least one
  line, and a weight on every per-kg line (409 `weights_missing`, `details.item_ids`). In one transaction it takes the
  next number `LE/B/<NNNN>` (one series, never reset, D13), freezes the snapshot, stores the PDF in the private bucket
  and marks a linked quotation `billed`. A failed issue changes nothing and uses no number. An issued bill is never
  edited.
- **Cancel** (owner, issued bills only) needs a `reason`. The linked quotation goes back to `approved` and can be
  billed again; the new bill gets a new number. Its PDF is then made again from the snapshot with a CANCELLED mark.
- **Discard** (`DELETE`) removes a draft; its events are kept.
- While a quotation has a draft or issued bill it is locked: edit, unlock and cancel are 409 `quotation_locked`.

## Added items and the star (D62)

Rule: `docs/BUSINESS_RULES.md` section 5a.

- Every quotation line and bill line has `item_status`: `approved` or `pending`, returned by the server and ignored
  on input (the client cannot set it).
- A line sent **with** `product_id` is a catalogue line: `approved`. A line sent **without** it is an added item. A
  new one, saved by the **owner**, creates a catalogue product (category "New items") and comes back with that
  `product_id` and `approved`; saved by **sales or office** it comes back with `product_id` null and `pending`. A
  line already stored under the same line id keeps its product and status when it is sent again; there is never a
  second product for it.
- `POST /quotations/{quotation_id}/items/{item_id}/approve` and `POST /bills/{bill_id}/items/{item_id}/approve`
  (permission `items.approve`, owner only) approve one pending line: the server creates the catalogue product, sets
  `product_id` and `item_status` `approved`, and returns the quotation or the bill. A line that is already
  `approved` is returned as it is (200, nothing changes). 404 for an unknown quotation, bill or line; a bill that is
  not a draft is 409 `invalid_transition` (an issued bill is frozen).
- The PDF prints ★ after a pending line's description, and a note on the last page (BUSINESS_RULES 5a).

## Dashboard, settings and the 15-day delete (A6)

- **Dashboard** (`GET /dashboard`, any staff who can view quotations) returns six counts for the Home screen:
  `drafts`, `confirmed`, `approved_to_bill` (approved quotations with no draft or issued bill), `bill_drafts`,
  `new_enquiries` and `expiring_soon` (drafts and confirmed quotations with 3 days or fewer left, FR-87).
  `new_enquiries` is always 0 until the enquiries inbox exists (A7).
- **Settings** (`GET /settings`, any signed-in staff; `PATCH /settings`, owner only) is one record: company name,
  address, phones, quotation terms, bill terms, `auto_delete_days` and four print switches. Send only the fields
  to change. A field set to `null`, an empty company name, or an `auto_delete_days` outside 1 to 365 (or not a
  whole number) is 400 `validation_failed` with the field named. Saving the same values again changes nothing.
  The logo is not stored yet, so `logo_url` is always `null`.
- **`auto_delete_days`** (default 15, D60) is the keep time of the daily delete below, of `expires_in_days` on
  quotations and of the dashboard `expiring_soon` count (3 days or fewer left). It does not change any PDF.
- **Print switches** `show_company_name`, `show_address`, `show_phone`, `show_email` (default true) choose which of
  the fixed company details the quotation and bill PDFs print. The details themselves are not editable. A
  quotation PDF follows the switches at the moment it is made; a bill PDF follows the switches saved in its
  snapshot when it was issued, so an issued bill never changes. Terms and notes are not affected.
- **15-day delete** is a background job, not an endpoint: every day at 02:00 IST (20:30 UTC) it deletes quotations
  in `draft`, `confirmed` or `cancelled` whose `quoted_at` is older than `auto_delete_days` (15 unless the owner
  changed it), and bill drafts created longer ago than that. It never deletes an approved or billed quotation, any quotation that has a bill, or an issued or
  cancelled bill; a deleted bill draft leaves its quotation `approved`. Each run writes one `job_runs` row with the
  number of rows deleted, or the error if it failed (nothing is deleted then). See `docs/BUSINESS_RULES.md` section 7.

## Mock mode (A0)

With `MOCK_API=true` (the Docker Compose default) every endpoint below is served from **fixed
placeholder data** built from the P0 sample catalog, so the screens can be built before the real
backend exists. Nothing is stored: a save returns the sample record with the version rules applied.
- Every mock response carries `X-Data-Source: mock-sample`.
- Sign in as `owner@example.test`, `sales@example.test`, `office@example.test` or
  `accountant@example.test` with any non-empty password; the role decides the permissions
  (`SECURITY.md`), the cookie and CSRF rules are the real ones.
- Send `X-Mock-Error: <code>` (any code in the table above) to any route to get that error. It is checked
  first, before the session, CSRF and permission checks, so it can force any code on any route.
  Natural errors also occur: an unknown id is 404, a stale `version` 409, Make bill on a draft quotation 409.
- Sample ids are stable: one quotation per status, bills (draft with weights, draft without weights,
  issued, cancelled) and enquiries are listed by the list routes.
- Without `MOCK_API` only the real endpoints exist: `/api/health` and, from A2, sign-in, sign-out, `/me` and
  `/users` (same contract as the mock), the catalog (A3), customers and quotations (A4), bills (A5); the rest follow
  milestone by milestone. The real ones need a
  user the owner created (`scripts/create_owner.py` for the first owner, `scripts/seed.py` for local sample users).

## Endpoints

| Method & path | Permission | Purpose |
|---|---|---|
| GET `/health` | public | `{ ok, time }`, no DB call; used by the connection monitor |
| POST `/auth/login` · POST `/auth/logout` | public / any staff | start and end a session (sets/clears cookie, returns CSRF token) |
| POST `/auth/change-password` | any staff | body `{ current_password, new_password }`; same password rules as a new account (12+ characters, no default or common words, not built from the email name, 256 at most); 204; ends the user's other sessions and clears `must_change_password`; a wrong current password is 400 `validation_failed` naming `current_password` and counts towards the lockout (423 when locked) |
| GET `/me` | any staff | profile, permission list and `must_change_password` (also in the login response) |
| GET `/dashboard` | `quotations.view` | counts: drafts, confirmed, approved (to bill), bill drafts, new enquiries, expiring soon (see "Dashboard, settings and the 15-day delete") |
| GET `/categories` · POST · DELETE `/{id}` | view: any staff; create, delete: `catalog.edit` | categories, published or not, in display order; a duplicate slug or an unknown parent is 400 `validation_failed`; DELETE refuses a category with products or sub-categories (409 `in_use`) |
| GET `/products?category&q&page&page_size` · GET `/{id}` | any staff | search (`q` matches name, grade, finish, variant label and sizes; `%` and `_` are literal) and detail (with variants and rates); the list includes unpublished and inactive products, check `is_published` and `is_active` |
| POST `/products` · DELETE `/{id}` | `catalog.edit` | create and delete. A variant must fit its product: `length` needs `length_option`, `sheet` needs width, length and thickness, a per-kg item sold by count or length needs `approx_grams_per_unit`; labels are unique within a product (400 `validation_failed`, field `variants.<n>.<name>`). Variants are set when the product is created. DELETE removes the variants too |
| PATCH `/categories/{id}` · PATCH `/products/{id}` · PATCH `/products/{id}/variants/{variant_id}` | any staff (D56) | edit a category, a product (including `category_id`, rate and flags) or one size (including its rate); see "Editing the catalog" below |
| GET `/customers?phone&q` · GET `/{id}` | `quotations.view` | lookup by phone, history |
| GET `/quotations?status&from&to&salesperson&town&q&page` | `quotations.view` | list (FR-80/81) |
| GET `/quotations/{id}` · GET `/{id}/events` | `quotations.view` | detail, activity log |
| PUT `/quotations/{id}` | `quotations.edit` | create or update (idempotent, `version`); body: customer, items (inputs only), discount, round_off, notes; returns server totals and number |
| POST `/quotations/{id}/confirm` | `quotations.edit` | draft → confirmed |
| POST `/quotations/{id}/approve` | `quotations.approve` | confirmed → approved |
| POST `/quotations/{id}/items/{itemId}/approve` | `items.approve` | owner approves a pending added item: joins the catalogue, star goes (D62) |
| POST `/quotations/{id}/lock` | `quotations.edit` | body `{ locked }`: lock or unlock a confirmed or approved quotation |
| POST `/quotations/{id}/cancel` | `quotations.edit` (approved: `quotations.cancel_approved`) | → cancelled |
| POST `/quotations/{id}/bill` | `bills.issue` | Make bill: approved quotation → new bill draft with a copy of its lines; 409 `invalid_transition` if not approved, `bill_exists` if it has one |
| PUT `/bills/{id}` | `bills.issue` | create a direct bill draft (no `quotation_id`) or update a draft (idempotent, `version`): customer, items with `actual_grams`, discount, round_off; returns server totals |
| POST `/bills/{id}/issue` | `bills.issue` | body `{ version, checked: true }` → number, snapshot, stored PDF; linked quotation → `billed` |
| DELETE `/bills/{id}` | `bills.issue` (creator) or owner | discard a draft only; anyone else gets 403 `forbidden_role` with `details.permission` `bills.issue` and `details.reason` `creator_or_owner_only`; 409 `invalid_transition` (`details.from`) when it is not a draft |
| GET `/bills/{id}` · GET `/bills?status&from&to&q&source` | `quotations.view` | bill and list; `source` = `quotation` or `direct` |
| POST `/bills/{id}/items/{itemId}/approve` | `items.approve` | same, for a bill draft (D62) |
| POST `/bills/{id}/cancel` | `bills.cancel` | issued bill; body `{ reason }`; linked quotation → `approved` |
| GET `/enquiries?status&page` · PATCH `/{id}` | `enquiries.manage` | inbox, status/notes/read |
| POST `/enquiries/{id}/convert` | `enquiries.manage` + `quotations.edit` | → draft quotation id |
| GET `/users` · POST · PATCH `/{id}` | `users.manage` | create with a temporary password (changed at first login), role, deactivate, reset password. A role change, deactivation or password reset ends that user's sessions; a reset also clears the lockout. Temporary and reset passwords must pass the password policy (12+ characters, no default or common words, not built from the email name): 400 `validation_failed` naming `temporary_password` or `reset_password`. 409 `owner_protected` when it would leave no active owner or an owner deactivates themselves |
| GET `/settings` · PATCH | view: any staff; write: `settings.edit` | company details, terms, `auto_delete_days` (1 to 365, default 15), PDF print switches (D60) |
| POST `/push/subscriptions` · DELETE | any staff | Web Push subscription; DELETE takes `?endpoint=` |
| GET `/exports/quotations.csv?from&to` | `exports.view` | accountant CSV |
| GET `/reports/summary?from&to&preset&group` | `reports.view` | FR-96 as JSON; `preset` = `this_week`, `last_week`, `this_month`, `last_month` (overrides `from`/`to`); `group` = `day` or `week` |
| GET `/reports/items?from&to&preset` | `reports.view` | FR-97 as JSON |
| GET `/reports/bills?from&to&preset&page` | `reports.view` | FR-98 as JSON |
| GET `/reports/{summary,items,bills}.{pdf,xlsx}?from&to&preset` | `reports.view` | landscape A4 PDF (WeasyPrint) or Excel (openpyxl); file name `Report-<type>-<from>-<to>.<ext>` |


PDFs (ADR 0007; `application/pdf`, `Content-Disposition: attachment`):

| Endpoint | Permission | Notes |
|---|---|---|
| GET `/quotations/{id}/pdf` | `quotations.view` | `confirmed` onward, else 409 `pdf_not_available`; rendered on demand; `Quotation-LE-QTN-2026-001.pdf` |
| GET `/bills/{id}/pdf` | `quotations.view` | issued or cancelled bills only; the PDF stored at issue (`pdf_key`); cancelled bills carry a CANCELLED watermark |

Public (used by the website):

| Method & path | Auth | Purpose |
|---|---|---|
| GET `/public/catalog` · GET `/public/products/{slug}` | public | published categories and products, **never rates**; used at build time for pre-rendering |
| POST `/public/enquiries` | Turnstile token + 5 per IP per hour | create enquiry; queues `notify_new_enquiry`; a missing or failed Turnstile token is 400 `validation_failed` with `details.fields` naming `turnstile_token`; the sixth in an hour is 429 |
