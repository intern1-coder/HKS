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
| 409 | `quotation_locked` | edit/cancel a quotation that has a bill draft or issued bill |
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

Millimetre sizes (D55): the sample catalog has 1.2 mm sheets and 19.05 mm pipes, so `size_mm` and `thickness_mm` travel as
decimal strings with at most 2 decimals and are stored as `numeric(7,2)` (A3). They come back without trailing zeros
(`"1.2"`, `"19.05"`, `"50"`). Sheet width and length are whole millimetres.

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
  `/users` (same contract as the mock; the rest follow milestone by milestone). The real ones need a
  user the owner created (`scripts/create_owner.py` for the first owner, `scripts/seed.py` for local sample users).

## Endpoints

| Method & path | Permission | Purpose |
|---|---|---|
| GET `/health` | public | `{ ok, time }`, no DB call; used by the connection monitor |
| POST `/auth/login` · POST `/auth/logout` | public / any staff | start and end a session (sets/clears cookie, returns CSRF token) |
| POST `/auth/change-password` | any staff | body `{ current_password, new_password }`; same password rules as a new account (12+ characters, no default or common words, not built from the email name, 256 at most); 204; ends the user's other sessions and clears `must_change_password`; a wrong current password is 400 `validation_failed` naming `current_password` and counts towards the lockout (423 when locked) |
| GET `/me` | any staff | profile, permission list and `must_change_password` (also in the login response) |
| GET `/dashboard` | `quotations.view` | counts: drafts, confirmed, approved (to bill), bill drafts, new enquiries, expiring soon |
| GET `/categories` · POST · PATCH `/{id}` · DELETE `/{id}` | view: any staff; write: `catalog.edit` | categories, published or not, in display order; a duplicate slug or an unknown parent is 400 `validation_failed`; DELETE refuses a category with products or sub-categories (409 `in_use`) |
| GET `/products?category&q&page&page_size` · GET `/{id}` | any staff | search (`q` matches name, grade, finish, variant label and sizes; `%` and `_` are literal) and detail (with variants, images, rates); the list includes unpublished and inactive products, check `is_published` and `is_active` |
| POST `/products` · PATCH `/{id}` · DELETE `/{id}` | `catalog.edit` | product CRUD. A variant must fit its product: `length` needs `length_option`, `sheet` needs width, length and thickness, a per-kg item sold by count or length needs `approx_grams_per_unit`; labels are unique within a product (400 `validation_failed`, field `variants.<n>.<name>`). Variants are set when the product is created; PATCH changes the product fields only. DELETE removes the variants and the stored images too |
| POST `/products/{id}/images` (multipart, field `file`) · DELETE `/images/{id}` | `catalog.edit` | upload: JPEG, PNG or WebP up to 10 MB and 50 megapixels, anything else is 400 `validation_failed` naming `file`; stored as a JPEG of at most 1600 px without EXIF in the catalog bucket (`products/<product_id>/<image_id>.jpg`); `url` is public read; delete removes the row and the file |
| GET `/customers?phone&q` · GET `/{id}` | `quotations.view` | lookup by phone, history |
| GET `/quotations?status&from&to&salesperson&town&q&page` | `quotations.view` | list (FR-80/81) |
| GET `/quotations/{id}` · GET `/{id}/events` | `quotations.view` | detail, activity log |
| PUT `/quotations/{id}` | `quotations.edit` | create or update (idempotent, `version`); body: customer, items (inputs only), discount, round_off, notes; returns server totals and number |
| POST `/quotations/{id}/confirm` | `quotations.edit` | draft → confirmed |
| POST `/quotations/{id}/approve` | `quotations.approve` | confirmed → approved |
| POST `/quotations/{id}/cancel` | `quotations.edit` (approved: `quotations.cancel_approved`) | → cancelled |
| POST `/quotations/{id}/bill` | `bills.issue` | Make bill: approved quotation → new bill draft with a copy of its lines; 409 `invalid_transition` if not approved, `bill_exists` if it has one |
| PUT `/bills/{id}` | `bills.issue` | create a direct bill draft (no `quotation_id`) or update a draft (idempotent, `version`): customer, items with `actual_grams`, discount, round_off; returns server totals |
| POST `/bills/{id}/issue` | `bills.issue` | body `{ version, checked: true }` → number, snapshot, stored PDF; linked quotation → `billed` |
| DELETE `/bills/{id}` | `bills.issue` (creator) or owner | discard a draft only; anyone else gets 403 `forbidden_role` with `details.permission` `bills.issue` and `details.reason` `creator_or_owner_only`; 409 `invalid_transition` (`details.from`) when it is not a draft |
| GET `/bills/{id}` · GET `/bills?status&from&to&q&source` | `quotations.view` | bill and list; `source` = `quotation` or `direct` |
| POST `/bills/{id}/cancel` | `bills.cancel` | issued bill; body `{ reason }`; linked quotation → `approved` |
| GET `/enquiries?status&page` · PATCH `/{id}` | `enquiries.manage` | inbox, status/notes/read |
| POST `/enquiries/{id}/convert` | `enquiries.manage` + `quotations.edit` | → draft quotation id |
| GET `/users` · POST · PATCH `/{id}` | `users.manage` | create with a temporary password (changed at first login), role, deactivate, reset password. A role change, deactivation or password reset ends that user's sessions; a reset also clears the lockout. Temporary and reset passwords must pass the password policy (12+ characters, no default or common words, not built from the email name): 400 `validation_failed` naming `temporary_password` or `reset_password`. 409 `owner_protected` when it would leave no active owner or an owner deactivates themselves |
| GET `/settings` · PATCH | view: any staff; write: `settings.edit` | company details, terms |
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
