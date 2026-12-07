# API contract

The contract between backend (Phase A) and the apps (Phases B, C). Built first (milestone A0)
as Zod schemas in `packages/contracts`, with MSW mocks returning synthetic data so the staff app
can be built before the backend is ready. **Any change here goes in the same PR as the change
to `packages/contracts`.**

## Conventions

- Base path `/api` on the staff app; website uses `/api/enquiry` on its own domain.
- JSON only. Money as integer paise, weight as integer grams, times as ISO-8601 UTC strings.
- Auth: `Authorization: Bearer <Supabase access token>`; every route names **one permission**
  (`SECURITY.md`). Checked before validation and before any side effect.
- Lists: `?page=1&page_size=25` → `{ items, page, page_size, total }`.
- Writes that may be retried (offline outbox) are idempotent by client-generated `id`.
- Error shape, always:

```json
{ "error": { "code": "version_conflict", "message": "Quotation changed on another device", "details": {} } }
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `validation_failed` | Zod validation; `details.fields` lists problems |
| 401 | `unauthenticated` | missing/expired token, inactive user |
| 403 | `forbidden_role` | role lacks the route's permission; `details.permission` |
| 404 | `not_found` | |
| 409 | `version_conflict` | stale `version` on save; `details.server` holds the current quotation |
| 409 | `invalid_transition` | status change not allowed (`BUSINESS_RULES.md` §3) |
| 409 | `weights_missing` | deliver or bill with unweighed per-kg lines; `details.item_ids` |
| 409 | `quotation_locked` | edit/cancel while an issued bill exists |
| 409 | `bill_exists` | generating a second bill |
| 409 | `not_checked` | bill request without `checked: true` |
| 429 | `rate_limited` | enquiry form |

## Endpoints

| Method & path | Permission | Purpose |
|---|---|---|
| GET `/health` | public | `{ ok, time }`, no DB call; used by the connection monitor |
| GET `/me` | any staff | profile and permission list |
| GET `/dashboard` | `quotations.view` | counts: drafts, confirmed, to deliver, new enquiries, expiring soon |
| GET `/categories` · POST · PATCH `/{id}` · DELETE `/{id}` | view: any staff; write: `catalog.edit` | categories |
| GET `/products?category&q&page` · GET `/{id}` | any staff | search and detail (with variants, images, rates) |
| POST `/products` · PATCH `/{id}` · DELETE `/{id}` | `catalog.edit` | product CRUD |
| POST `/products/{id}/images/upload-url` · DELETE `/images/{id}` | `catalog.edit` | signed upload URL, delete image |
| GET `/customers?phone&q` · GET `/{id}` | `quotations.view` | lookup by phone, history |
| GET `/quotations?status&from&to&salesperson&town&q&page` | `quotations.view` | list (FR-80/81) |
| GET `/quotations/{id}` · GET `/{id}/events` | `quotations.view` | detail, activity log |
| PUT `/quotations/{id}` | `quotations.edit` | create or update (idempotent, `version`); body: customer, items (inputs only), discount, round_off, notes; returns server totals and number |
| POST `/quotations/{id}/confirm` | `quotations.edit` | draft → confirmed |
| POST `/quotations/{id}/approve` | `quotations.approve` | confirmed → approved |
| POST `/quotations/{id}/cancel` | `quotations.edit` (approved: `quotations.cancel_approved`) | → cancelled |
| PUT `/quotations/{id}/weights` | `deliveries.edit` | `[{ item_id, actual_grams }]`; recomputes amounts |
| PUT `/quotations/{id}/loaded` | `deliveries.edit` | `[{ item_id, is_loaded }]` |
| POST `/quotations/{id}/deliver` | `deliveries.edit` | approved → delivered |
| GET `/deliveries` | `quotations.view` | approved quotations, oldest first |
| POST `/quotations/{id}/bill` | `bills.issue` | body `{ version, checked: true }` → bill with snapshot |
| GET `/bills/{id}` · GET `/bills?from&to&q` | `quotations.view` | bill and list |
| POST `/bills/{id}/cancel` | `bills.cancel` | body `{ reason }` |
| GET `/enquiries?status&page` · PATCH `/{id}` | `enquiries.manage` | inbox, status/notes/read |
| POST `/enquiries/{id}/convert` | `enquiries.manage` + `quotations.edit` | → draft quotation id |
| GET `/users` · POST · PATCH `/{id}` | `users.manage` | invite, role, deactivate |
| GET `/settings` · PATCH | view: any staff; write: `settings.edit` | company details, terms |
| POST `/push/subscriptions` · DELETE | any staff | Web Push subscription |
| GET `/exports/quotations.csv?from&to` | `exports.view` | accountant CSV |
| POST `/jobs/weekly-export` | cron secret | weekly backup export |

Website (`apps/web`):

| Method & path | Auth | Purpose |
|---|---|---|
| POST `/api/enquiry` | Turnstile token + rate limit | create enquiry, notify owner/office |

Website pages read the published catalog server-side at build time through `packages/api`
public functions (no prices returned).
