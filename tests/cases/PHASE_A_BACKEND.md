# Test cases: Phase A (backend)

Format and rules: `tests/README.md`. Money in paise, weight in grams. All start as `Not run`.
Seed users: `owner@example.test`, `sales@example.test`, `office@example.test`,
`accountant@example.test`. Integration tests run against Docker PostgreSQL (`lakshmi_test`) and SeaweedFS.

## A0 Contract and mocks
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A0-01 | NFR-11 | int | With `MOCK_API=true`, call every operation in `docs/openapi.json` (owner session, CSRF header, sample ids from the P0 sample catalog); validate each response status and body against its schema in `docs/openapi.json` | every operation is called once; all valid; the set of operations called equals the set in `docs/openapi.json` | Pass | 2026-12-09: `tests/unit/test_mock_api_contract.py::test_a0_01_*` and, over HTTP, `tests/integration/test_mock_api_live.py`: 57 of 57 operations called, status and body valid against `docs/openapi.json` |
| A0-02 | NFR-11 | unit | Every endpoint row in `docs/API.md` exists in `docs/openapi.json` with the same method and path; `uv run python scripts/export_openapi.py --check` | none missing, none extra; the check exits 0 on a fresh export and exits 1 after `docs/openapi.json` is edited | Pass | 2026-12-09: `tests/unit/test_openapi_docs.py` (2 passed): docs and schema match both ways; `export_openapi.py --check` exit 0 fresh, exit 1 after an edit |
| A0-03 | NFR-11 | unit | Send `X-Mock-Error: <code>` for each documented error code (`validation_failed` 400, `unauthenticated` 401, `csrf_failed` 403, `forbidden_role` 403, `account_locked` 423, `not_found` 404, `version_conflict` 409, `invalid_transition` 409, `weights_missing` 409, `quotation_locked` 409, `bill_exists` 409, `not_checked` 409, `pdf_not_available` 409, `rate_limited` 429); also a malformed body and an unknown id | each gives the documented HTTP status and the body `{error:{code,message,details}}` with the `details` keys documented in `docs/API.md`; a malformed body gives 400 `validation_failed` with `details.fields`, an unknown id 404 `not_found` | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_03_*` (14 forced codes, malformed body, unknown id, 11 natural 409s): statuses and shape as documented |
| A0-04 | NFR-11 | unit | Load `tests/fixtures/rules/*.json` (amounts, totals, weights, numbering from `plans/ACCEPTANCE_CASES.md`) and the fixture factory | valid JSON; every money value is an integer number of paise, every weight an integer number of grams; the cases listed in `plans/ACCEPTANCE_CASES.md` (24 pcs elbow, est. and actual pipe weight, 5 sheets, discount and round off, `12.3456` rejected) are present with the expected paise; the factory builds a valid synthetic quotation and customer | Pass | 2026-12-09: `tests/unit/test_golden_rules.py` (rules files valid, integers only, acceptance cases and 12.3456 present, factory requests valid against the schema) |
| A0-05 | NFR-11 | unit | Auth conventions: call a protected route without the session cookie; with the cookie but without `X-CSRF-Token` on a POST, PUT, PATCH and DELETE; log in as each of the four seed users and call `/me` | 401 `unauthenticated`; 403 `csrf_failed`; login sets an HTTP-only `SameSite=Lax` cookie and returns the CSRF token and the user; `/me` lists the role's permissions as in `docs/SECURITY.md`; a wrong email or a wrong password gives the same 401 message | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_05_*`: 401, 403 `csrf_failed` on POST, PUT, PATCH, DELETE, cookie flags, four roles list the SECURITY.md permissions, same 401 for wrong email and password |
| A0-06 | NFR-11 | unit | Permission checks (`docs/SECURITY.md`): accountant PUT a quotation; sales cancel an approved quotation; sales cancel a bill; office open `/reports/summary`; sales open `/users`; sales open `/exports/quotations.csv`; every role GET `/settings` | 403 `forbidden_role` with `details.permission` set to the route's permission for the first six; 200 for `/settings`; the permission check comes before body validation (an invalid body from a forbidden role still gives 403) | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_06_*`: six forbidden calls give 403 with the right `details.permission`; permission check before body validation |
| A0-07 | NFR-11 | unit | Walk every operation's response schema and every mock response in `docs/openapi.json` for field names and number types | money fields (`*_paise`) and weights (`*_grams`) are `integer` in the schema and whole numbers in the responses; quantities are strings with at most 3 decimals; no field named `gst`, `gstin`, `hsn` or containing `tax` anywhere | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_07_*`: every `*_paise` and `*_grams` is an integer in the schema and in 57 responses; no gst, hsn or tax field |
| A0-08 | NFR-11 | unit | `GET /public/catalog` and `GET /public/products/{slug}` (no session) and an unknown slug | 200 with published categories and products only; no `rate`, `*_paise` or `price` field at any depth; unknown or unpublished slug gives 404 `not_found` | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_08_*`: no rate, price or amount key at any depth; unknown and unpublished slugs are 404 |
| A0-09 | NFR-11 | unit | Mock data labelling: any mock response; the `info.description` of `docs/openapi.json`; the products returned by `/products` | every mock response carries the header `X-Data-Source: mock-sample`; the OpenAPI description says the data is placeholder; each product has `specs.sample = true`; customers are synthetic (`@example.test` emails, fake phone numbers) | Pass | 2026-12-09: `test_mock_api_contract.py::test_a0_09_*`: `X-Data-Source: mock-sample` on mock responses (not on health); description says placeholder; every product `specs.sample` |
| A0-10 | NFR-11 | unit | Start the app with `MOCK_API=false` and call `/api/health` and any stub route; export the schema in that mode | `/api/health` is 200 `{ok:true,time}`; the stubs are not mounted (404); the schema export still lists every operation (it is built with the stubs on) | Pass | 2026-12-09: `tests/unit/test_mock_mode_off.py` (2 passed): only `/api/health` with `mock=False`; export includes everything and equals `docs/openapi.json` |
| A0-11 | NFR-11 | int | `DB_HOST_PORT=55432 docker compose -f infra/docker-compose.yml up -d --build --wait`; run the A0-01 walk over HTTP against `http://localhost:8000` (`uv run pytest ../tests/integration -m live`); the CI docker job runs the same | every operation answers with its documented status and a body valid against `docs/openapi.json` through the real server | Pass | 2026-12-09: `DB_HOST_PORT=55432 docker compose ... up -d --build --wait`, then `uv run pytest ../tests/integration -m live`: 2 passed over HTTP; the server's `/api/openapi.json` equals `docs/openapi.json` |
| A0-12 | NFR-11 | unit | `cd frontend && npm run generate:api -w shared`, then `npm run check:api -w shared`; edit `frontend/shared/src/api/schema.d.ts` by one character and run the check again; `npm test` | the check exits 0 on a fresh generation and non-zero after the edit; the generated types contain every path in `docs/openapi.json`; the client unit tests pass (CSRF header added after login, error body parsed into `{code,message,details}`, no request leaves the test process) | Pass | 2026-12-09: `npm run check:api` exit 0 fresh, exit 1 after a one-word edit of `schema.d.ts`, exit 0 restored; `npm test`: 7 passed (every path in the types, CSRF header, ApiError, unknown path does not compile) |
| A0-13 | NFR-11 | unit | CI: push the branch; also run `export_openapi.py --check` after editing a route's response model without regenerating | CI fails on the stale `docs/openapi.json` and on a stale generated client; passes on the branch as pushed | Pass | 2026-12-09: CI run 48256284275 on `p1/mock-api` (b263675): backend, frontend and docker jobs success; the stale-schema and stale-client checks exit 1 locally (A0-02, A0-12) and run in CI |
| A0-14 | NFR-11 | unit | Declared responses: for every operation of `docs/openapi.json` collect the HTTP statuses its handler can raise (auth, CSRF, permission, validation, not found, 409s, 423, 429) and compare with the declared `responses`; look for the default 422 | every status an operation can answer with is declared with the `ErrorResponse` schema (login declares 401 and 423); no 422 and no `HTTPValidationError` anywhere; validation is declared as 400 `validation_failed` | Pass | 2026-12-09: `tests/unit/test_mock_api_review_fixes.py::test_a0_14_*`: no 422, no `HTTPValidationError`, standard errors declared on every operation, login declares 401 and 423 |
| A0-15 | NFR-11 | unit | Review fixes: bill list searched by quotation number and by phone; `customer.address` kept in a saved quotation; `DELETE /bills/{id}` by a user who is neither the creator nor the owner; a public enquiry with an invalid Turnstile token; `pcs`, `sheet` and `length` quantities of `"0"` and `"2.5"`; paise above 10^12 and grams above 10^9; a 405; the `Secure` cookie flag with `COOKIE_SECURE=true` | bill list finds a bill by quotation number and by phone; the address comes back; 403 `forbidden_role` with `details.permission` and a reason; 400 `validation_failed` with `details.fields` naming `turnstile_token`; whole numbers of at least 1 are required for those units; out-of-range money and weights are 400; 405 is answered as 404 `not_found`; the cookie carries `Secure` only when configured | Pass | 2026-12-09: `test_mock_api_review_fixes.py::test_a0_15_*`: bill search by quotation number and phone, address kept, discard 403/409, spam check 400, quantity rules, bounds, 405 as 404, Secure cookie when configured |

## A1 Skeleton
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A1-01 | — | int | GET `/api/health` with the database engine and session factory replaced by objects that raise on any use | 200 `{ok:true,time}` with `time` an ISO-8601 UTC string; no DB query is made | Pass | 2026-12-09: `tests/integration/test_a1_skeleton.py::test_a1_01_health_makes_no_database_call` passed (engine and session factory raise on use; 200, UTC time) |
| A1-02 | — | int | On the `_test` database: `alembic upgrade head`, snapshot the schema (tables, columns, indexes, constraints), `alembic downgrade base`, `alembic upgrade head`, snapshot again | all three commands exit 0; the first and second snapshot are identical; after the downgrade only `alembic_version` is left | Pass | 2026-12-09: `test_a1_02_migrate_up_down_up` passed; also `alembic upgrade head`, `downgrade base`, `upgrade head` exit 0 on the dev DB. Baseline is empty, so the snapshot is only `alembic_version`; A2 must add a populated-schema check |
| A1-03 | NFR-05 | int | Read `infra/docker-compose.yml`: every published port of `db` and `s3` | each is bound to `127.0.0.1`, none to all interfaces; the staging firewall check is **Deferred to deployment phase** (D54) | Pass | 2026-12-09: `test_a1_03_db_and_s3_ports_bind_to_loopback_only[db,s3]` passed; `docker ps` shows `127.0.0.1:55432->5432`, `127.0.0.1:8333`, `127.0.0.1:9333`. Staging firewall part: deferred to deployment phase (D54) |
| A1-04 | — | int | Start pytest in a subprocess with `TEST_DATABASE_URL` set to a database name not ending in `_test` (for example `.../lakshmi`) | the run exits with code 2 and prints "Refusing to run"; no test executes | Pass | 2026-12-09: `test_a1_04_refuses_a_database_that_is_not_a_test_database` passed (exit 2, "Refusing to run", no test ran) |
| A1-05 | NFR-05 | unit | Build `Settings` for `APP_ENV=staging` and `production` with each of: `MOCK_API=true`, `COOKIE_SECURE=false`, empty S3 keys, the local default database password, a `DATABASE_URL` that is not `postgresql+asyncpg://`; also a valid production set and the local defaults | each bad production or staging value is refused with a message naming the setting (all problems in one error); the valid production set and the local defaults load; no message contains a secret value | Pass | 2026-12-09: `tests/unit/test_a1_config.py::test_a1_05_*` passed (10 staging/production refusals, all problems in one error, no secret in message, asyncpg scheme in every env, startup refusal, malformed value names the setting only) |
| A1-06 | — | unit | Read `.github/workflows/ci.yml` | the backend job runs ruff check, ruff format --check, mypy, `alembic upgrade head`, a downgrade to base and a second upgrade, the OpenAPI check and pytest | Pass | 2026-12-09: `test_a1_06_ci_backend_job_runs_every_check_in_order` passed |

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
| A2-10 | FR-01 | int | POST `/api/auth/login` with a correct email (any letter case, surrounding spaces) and password for each of the 4 roles | 200; body `csrf_token` and `user` (id, email, full_name, phone, role, permissions per `SECURITY.md`); `Set-Cookie: lakshmi_session`; `last_login_at` set; no `password_hash` or token hash anywhere in the body | Not run | |
| A2-11 | FR-01 | int | Login, then POST `/api/auth/logout` with the CSRF header, then GET `/api/me` with the old cookie | logout 204 and the cookie is cleared; the `sessions` row is gone; `/api/me` 401 `unauthenticated` | Not run | |
| A2-12 | FR-01 | int | Login with an unknown email, a wrong password, and a deactivated user with the right password | all three: 401 `unauthenticated` with the identical message and `details`; the response never contains the email or says which part was wrong | Not run | |
| A2-13 | FR-01 | int | Fail login 5 times; read `locked_until`; log in with the right password; set `locked_until` into the past and log in again; fail 3 times, log in correctly, fail once more | 5th failure is still 401; then 423 `account_locked` with `details.locked_until` about 15 minutes ahead, also for the right password; after expiry login works and `failed_login_count` is 0; a success resets the count (3 failures + success + 1 failure leaves 1) | Not run | |
| A2-14 | FR-01 | int | Session lifetime: a session with `expires_at` in the past; a session of 29 days; a cookie with a changed character; a cookie for a deleted user | past expiry: 401; valid session: 200 and `expires_at` is 30 days after login; tampered or unknown cookie: 401 | Not run | |
| A2-15 | FR-01 | int | Order of checks on `POST /api/users`: no cookie and no CSRF; cookie but no or wrong CSRF; sales with a valid CSRF and an invalid body; owner with a valid CSRF and an invalid body | 401, then 403 `csrf_failed`, then 403 `forbidden_role` (before any 400), then 400 `validation_failed` | Not run | |
| A2-16 | FR-02 | int | Owner POST `/api/users` (email with capitals, role `office`, strong temporary password); then that user logs in with it; then a duplicate email | 201; email stored lower case; `must_change_password` true; the stored hash is Argon2 and never the password; the new user logs in; duplicate email: 400 `validation_failed` naming `email`; no response or log line holds the password | Not run | |
| A2-17 | FR-02 | int | Owner GET `/api/users`; sales, office and accountant GET `/api/users` | owner 200 with every user and no secrets (no hash, no lockout counters); the other three 403 `forbidden_role`, `details.permission` `users.manage` | Not run | |
| A2-18 | FR-02 | int | Owner PATCH role of a signed-in sales user to `accountant`; PATCH an unknown id; PATCH with no CSRF | role updated; that user's sessions are deleted (their next call 401) and a fresh login shows the new permissions; unknown id 404; no CSRF 403 | Not run | |
| A2-19 | FR-02 | int | Owner PATCH `reset_password` (strong) on a locked user with two sessions, then a weak one | sessions deleted, lockout cleared, `must_change_password` true; old password 401, new one logs in; the weak value is 400 `validation_failed` naming `reset_password` and nothing changes | Not run | |
| A2-20 | FR-02 | int | Last-owner guard: sole owner deactivates self; sole owner changes own role; owner deactivates self while a second owner exists; demote the second owner while the first exists; deactivate another owner | the first three: 409 `owner_protected` with `details.reason` (`self` or `last_owner`) and nothing changes; the last two succeed; at least one active owner always remains | Not run | |
| A2-21 | FR-01 | unit | Password policy `backend/app/domain/passwords.py`: shorter than 12 characters, `lakshmi`, `lakshmi12345`, `password1234`, the email local part, one repeated character, a sequence, a strong passphrase | every weak value is refused with a reason that never repeats the password; the strong passphrase is accepted | Not run | |
| A2-22 | NFR-05 | unit | Settings: `SESSION_SECRET` empty, short or a placeholder in staging and production; the local default; a long random value | staging and production refuse a missing, shorter than 32 characters or placeholder secret by naming `SESSION_SECRET`; local and test start with a development default; a long value loads | Not run | |
| A2-23 | NFR-05 | int | On the `_test` database: `alembic upgrade head`; list tables, columns, indexes, constraints, enum types and functions; `alembic downgrade base`; upgrade again | `users`, `sessions` and `quotation_events` exist with the columns of `DATABASE.md`, unique lower-case email, role enum; downgrade leaves only `alembic_version` and no enum type or function; the second upgrade gives the identical snapshot | Not run | |
| A2-24 | FR-03 | int | Insert a `quotation_events` row (actor a real user); UPDATE it; try an unknown `type` | the insert works; UPDATE is refused by the trigger (exact database error); an unknown type is refused by the enum | Not run | |
| A2-25 | NFR-11 | unit | Real app (mock off) against the mock app: `login`, `logout`, `get_me`, `list_users`, `create_user`, `update_user` paths; `docs/openapi.json` and the generated client; `X-Mock-Error: owner_protected` | request bodies, response statuses and schemas, `x-permission` and operation ids are identical (apart from the mock-only header); `export_openapi.py --check` and `npm run check:api` pass; the new code `owner_protected` is in `API.md`, the schema, the client and the mock | Not run | |
| A2-26 | NFR-11 | unit | `MOCK_API=true` after A2: login, `/me`, users with the A0 mock users | behaves as in A0 (A0 cases still Pass); the real auth routes are not mounted in mock mode | Not run | |
| A2-27 | FR-01 | int | `scripts/seed.py` in local mode twice; in production mode with a weak password, with an `example.test` email, and with a strong password | creates the first owner once with a generated password printed one time (never stored in plain); the second run changes nothing; production without both env values, or with a weak password or `example.test` email: refuses with exit 2 and a message that never shows the password; a strong value creates the owner | Not run | |
| A2-28 | FR-02 | int | Two owners; at the same moment each demotes the other (concurrent requests), repeated 10 times | never zero active owners: exactly one request succeeds and the other gets 409 `owner_protected` | Not run | |

## A3 Catalog
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A3-01 | FR-10 | int | Office creates category + product with variant | 201; listed in `/api/products?category=` | Not run | |
| A3-02 | FR-10 | int | Sales creates a product | 403 | Not run | |
| A3-03 | FR-11 | int | Upload a 4000 px JPEG to a product | stored in SeaweedFS resized to max 1600 px; image listed with its key | Not run | |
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
| A4-36 | FR-21 | int | Server clock at 2026-12-31 23:59:30 IST: create a quotation; then at 2027-01-01 00:00:30 IST create another (last 2026 number `LE/QTN/2026/042`) | first `LE/QTN/2026/043`; second `LE/QTN/2027/001`; the 2026 counter is untouched | Not run | |
| A4-37 | FR-21 | int | Same moment in UTC: 2026-12-31 18:45 UTC (= 2027-01-01 00:15 IST) | number uses 2027 (IST year), `LE/QTN/2027/…` | Not run | |
| A4-38 | FR-21 | int | 1,000th quotation of a year | `LE/QTN/2026/999` then `LE/QTN/2026/1000` (grows to 4 digits) | Not run | |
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
| A4-21 | FR-61 | int | GET approved quotation; GET confirmed one | approved: `can_make_bill: true`; confirmed: false; no `/deliveries` endpoint exists (404) | Not run | |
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
| A4-39 | FR-41 | int | Text of a rendered quotation PDF | note reads "Pipe and rod amounts are final after weighing (kg.gm) when the bill is made. Rates are valid for 15 days."; the word "delivery" does not appear (D52) | Not run | |
| A4-35 | NFR-03 | int | Render a 40-line quotation | under 2 s in the API image on the local stack (repeat on the staging server in the deployment phase, D54) | Not run | |

## A5 Bills
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A5-01 | FR-70 | int | Make bill on an approved quotation | bill `draft`, number null, lines copied exactly (paise, grams), `quotation_id` set | Not run | |
| A5-02 | FR-71 | int | In the draft: remove a line, add a line, change a quantity and a rate | draft totals recomputed by the server; quotation lines, totals and `version` unchanged | Not run | |
| A5-03 | FR-72 | int | PUT `actual_grams` 180250 on a pipe line at ₹245.00/kg | amount 4416125 paise; event `weights_entered` | Not run | |
| A5-04 | FR-70 | int | Make bill on draft / confirmed quotation | 409 `invalid_transition` | Not run | |
| A5-05 | FR-71 | int | Issue without `checked:true` | 409 `not_checked` | Not run | |
| A5-06 | FR-72 | int | Issue with an unweighed pipe line | 409 `weights_missing`, `details.item_ids` | Not run | |
| A5-07 | FR-73 | int | Issue a valid draft | number `LE/INV/2026/001` (D13), snapshot equals the draft lines, `issued_at` server time; quotation `billed`, `billed_at` set | Not run | |
| A5-27 | FR-73 | int | Issue a bill at 2026-12-31 23:59:30 IST (last `LE/INV/2026/015`), then one at 2027-01-01 00:00:30 IST; issue a 2026 bill draft created in December on 2 January | `LE/INV/2026/016`; `LE/INV/2027/001`; the December draft gets `LE/INV/2027/002` (year of issue) | Not run | |
| A5-08 | FR-70 | int | Make bill again on a quotation with a draft or issued bill | 409 `bill_exists` | Not run | |
| A5-09 | FR-74 | int | Edit a quotation that has a bill draft; one with an issued bill | 409 `quotation_locked` both | Not run | |
| A5-10 | FR-74 | int | Sales cancels an issued bill; owner cancels with reason | 403; owner: bill `cancelled`, quotation back to `approved`, Make bill allowed again | Not run | |
| A5-11 | FR-73 | int | Change product name after issue | bill snapshot unchanged | Not run | |
| A5-12 | FR-73 | int | Issue with stale version | 409 `version_conflict` | Not run | |
| A5-14 | FR-71 | int | PUT an issued bill; DELETE an issued bill; DELETE a draft as its creator | 409 `invalid_transition` twice; draft deleted, quotation stays approved | Not run | |
| A5-13 | FR-75 | int | Issue a bill; GET `/bills/{id}/pdf` twice; then edit a product name | PDF stored at `pdf_key`; both downloads byte-identical; still identical after the product edit | Not run | |
| A5-15 | FR-75 | int | Render fixture `tests/fixtures/pdf/bill-6-lines.json` (one-page invoice data) | 1 page; text in order: Lakshmi Enterprises, address, phone, LE monogram, Billed To, customer, Invoice No. `LE/INV/2026/001`, Invoice Date `07 December 2026`, 6 rows, Subtotal and Total `₹ 63,765.00`, "Rupees Sixty-Three Thousand Seven Hundred Sixty-Five Only", Thank You!, contact row; no "Stainless Steel and HPL Sheets" | Not run | |
| A5-16 | FR-75 | int | Render `bill-24-lines.json` (two-page invoice data) | 2 pages; rows 01–18 then 19–24; header, billed-to block, table header, INVOICE side title and contact row on both pages; totals, words and Thank You! only on page 2; Total `₹ 1,31,275.00` (Indian grouping); words "Rupees One Lakh Thirty-One Thousand Two Hundred Seventy-Five Only"; "Page 1 of 2" | Not run | |
| A5-17 | FR-72 | int | Bill with weighed pipe `180.250 kg` | Qty `180.250`, amount from actual weight; no "estimate" or weighing note anywhere | Not run | |
| A5-18 | FR-75 | int | Text and images of every bill PDF | no "GST", "GSTIN", "HSN", "CGST", "SGST", "IGST" or tax %; `pdfimages` lists 0 images | Not run | |
| A5-19 | FR-74 | int | Cancel a bill, download its PDF | same layout with a light-grey "CANCELLED" watermark; the original stored file is kept | Not run | |
| A5-20 | NFR-08 | unit | Amount in words for 0.50, 1,00,000.00, 12,34,567.89 and 1,00,00,000.00 rupees | "Rupees Zero and Fifty Paise Only"; "Rupees One Lakh Only"; "Rupees Twelve Lakh Thirty-Four Thousand Five Hundred Sixty-Seven and Eighty-Nine Paise Only"; "Rupees One Crore Only" | Not run | |
| A5-21 | FR-76 | int | PUT `/bills/{new id}` without quotation as sales; as accountant | sales: direct bill draft, no quotation; accountant: 403 | Not run | |
| A5-22 | FR-76 | int | Direct draft: confirm/approve endpoints do not apply; GET `/quotations` | no quotation row created; not listed in quotations | Not run | |
| A5-23 | FR-77 | int | Issue a direct draft with an unweighed pipe line; without `checked` | 409 `weights_missing`; 409 `not_checked` | Not run | |
| A5-24 | FR-77/79 | int | Issue a weighed, checked direct draft | number from the same `LE/INV` series as quotation bills; snapshot has no quotation number; nothing left to deliver | Not run | |
| A5-25 | FR-78 | int | GET `/bills?source=direct`; `?status=draft` | direct bills only; drafts only | Not run | |
| A5-26 | FR-75 | int | Text of a bill PDF from a quotation and of a direct bill PDF | "Quotation No. LE/QTN/…" under Invoice Date on the first; no Quotation No. line on the direct bill; contact row on every page, Thank You! only on the last (D45) | Not run | |

## A6 Jobs, dashboard, settings
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A6-01 | FR-85 | int | Seed drafts 16 d and 14 d old, confirmed 16 d, cancelled 16 d; run the `purge_unapproved_quotations` task | 16-day draft, confirmed, cancelled deleted; 14-day kept; `job_runs` count 3 | Not run | |
| A6-02 | FR-86 | int | Approved 30 d, billed 30 d, quotation with a cancelled bill 30 d; run purge | none deleted | Not run | |
| A6-07 | FR-78 | int | Bill draft 16 d old (from a quotation) and direct bill draft 16 d old; issued bill 30 d; run purge | both drafts deleted, quotation stays approved; issued bill kept | Not run | |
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
| A7-06 | NFR-06 | int | CSV export as accountant | rupees with 2 decimals, approved/billed quotations and issued bills only | Not run | |

## A8 Sync hardening
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A8-01 | FR-112 | int | Replay 5 outbox saves out of order | final state = latest version; no duplicates | Not run | |
| A8-02 | FR-113 | int | Offline edit vs online edit of same draft | one 409 conflict; no silent overwrite | Not run | |
| A8-03 | FR-110 | int | `/api/health` p95 over 100 calls locally | < 100 ms | Not run | |

## A9 Owner reports
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| A9-01 | FR-95 | int | `preset=this_week` on Wednesday 2026-12-09 10:00 IST; `last_month` on 2026-12-07 | from 2026-12-07 to 2026-12-13 (Mon–Sun, IST); 2026-11-01 to 2026-11-30 | Not run | |
| A9-02 | FR-96 | int | Fixture: 10 quotations (6 approved, 4 not), 5 bills (2 direct, 1 cancelled) in the range | counts exact; bill total = sum of the 4 issued bills' snapshot totals to the paisa; cancelled listed apart | Not run | |
| A9-03 | FR-96 | int | Same fixture grouped by salesperson and by week | each group's figures add up to the overall summary | Not run | |
| A9-04 | FR-97 | int | Items report on the fixture | per item and size: quantity, unit, weight grams summed, amount; only issued bills | Not run | |
| A9-05 | FR-98 | int | Bills report | one row per bill line; every issued bill in range present; none outside the range (IST day edges 00:00 and 23:59:59) | Not run | |
| A9-06 | FR-99 | int | Download `summary.pdf`, `items.pdf`, `bills.pdf` | `application/pdf`; every page landscape A4 (842 × 595 pt); header, range and "Page x of y"; totals match the JSON | Not run | |
| A9-07 | FR-99 | int | Download `.xlsx` for each report; open with openpyxl | one sheet per report; header frozen; money cells numeric with 2 decimals; totals row equals JSON totals exactly | Not run | |
| A9-08 | FR-99 | int | Text of every report file | no "GST", "GSTIN", "HSN" or tax % | Not run | |
| A9-09 | FR-95 | int | Any `/reports/*` as sales and office; as accountant | sales, office: 403 `forbidden_role`; accountant: 200 incl. PDF and Excel (D51) | Not run | |
