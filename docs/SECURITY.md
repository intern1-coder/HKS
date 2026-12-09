# Security and data

## Access

- Email + password created by the owner [D17]; no public sign-up. Passwords hashed with Argon2;
  temporary password must be changed at first login: while `must_change_password` is set every route
  except `POST /auth/change-password`, `POST /auth/logout` and `GET /me` answers 403
  `password_change_required`. Changing it ends the user's other sessions.
- Server-side sessions: random token in an HTTP-only, Secure, SameSite=Lax cookie; only HMAC hashes
  stored. Sessions last 30 days on a device (shared counter phones stay signed in, FR-03) and end on
  logout, deactivation, role change or password reset.
- CSRF token required on every state-changing request.
- 5 failed logins lock the account for 15 minutes (423 `account_locked`; the count restarts after a
  lock, a good login or a password reset); the sign-in error is the same for an unknown email, a wrong
  password and a deactivated account. Accepted trade-off: only an existing account can answer 423, so
  repeated failures can reveal that an email exists; passwords are at most 256 characters.
- Passwords the owner sets must have 12+ characters, no default or common words (`lakshmi`, `password`,
  ...) and not contain the person's email name (`backend/app/domain/passwords.py`). Staging and
  production also refuse to start without a random `SESSION_SECRET` (32+ characters), the HMAC key of
  the stored token hashes.
- HTTPS only (TLS 1.2+, HSTS). CORS allows only the staff and website origins.
- The database and S3 storage admin ports are never exposed publicly; the browser has no database
  access.
- Website enquiry endpoint: Turnstile check, 5 requests per IP per hour, size limits, stores a
  hash of the IP only.

## Permissions

| Permission | owner | sales | office | accountant |
|---|---|---|---|---|
| `quotations.view` | ✓ | ✓ | ✓ | ✓ |
| `quotations.edit` (create, edit, confirm, cancel unapproved) | ✓ | ✓ | ✓ | |
| `quotations.approve` | ✓ | ✓ | ✓ | |
| `quotations.cancel_approved` | ✓ | | | |
| `bills.issue` (make, edit, weigh, issue bills, incl. direct, D47/D49) | ✓ | ✓ | ✓ | |
| `bills.cancel` | ✓ | | | |
| `catalog.edit` | ✓ | | ✓ | |
| `enquiries.manage` | ✓ | ✓ | ✓ | |
| `exports.view` | ✓ | | ✓ | ✓ |
| `reports.view` (reports, D50/D51) | ✓ | | | ✓ |
| `settings.edit`, `users.manage` | ✓ | | | |

The list lives in `backend/app/domain/permissions.py` and is returned by `/api/me`; the UI hides
what the API would refuse.
Owner cannot deactivate themselves or remove the last active owner.

## Data

- Customer names and phones are personal data: staff only, never on the website, never in logs.
- Secrets only in server environment variables or the host's secret store; `.env.example` lists
  names only.
- Backups: daily `pg_dump` (or the managed database's daily backups) kept 30 days off the server,
  plus the weekly CSV export to a private bucket. Restore rehearsed before go-live.
- Bills and approved quotations are never auto-deleted.
- Audit: `quotation_events` is insert-only.

## Deployment checks (D54: done in the deployment phase, before go-live)

- **Sign-in email hint.** Only an account that exists can answer 423 `account_locked`, so a person who
  tries five wrong passwords on an email learns whether it is a staff account. Accepted for now. Before
  go-live: the owner confirms this is acceptable, and `POST /api/auth/login` and
  `POST /api/auth/change-password` get a per-IP rate limit at the reverse proxy. Check on staging that
  five failures on an unknown email never answer 423 and that the proxy limit answers before the
  application does.
- `COOKIE_SECURE=true`, a random `SESSION_SECRET` of 32+ characters and no `MOCK_API` (the application
  refuses to start otherwise); the first owner made with `scripts/create_owner.py`.
- **Upload size.** The application reads at most 10 MB of an uploaded image into memory, but the web
  framework receives the whole multipart body before the permission check. Set a request body limit at
  the reverse proxy for `POST /api/products/{id}/images` (for example 12 MB), and confirm on staging that
  a larger body is refused by the proxy.
- **Catalog bucket.** `S3_PUBLIC_BASE_URL` must be the public https address of the catalog bucket (the
  application refuses to start in staging and production without it); the bucket allows public read of
  `products/` only and no listing, and the private bucket stays closed.
