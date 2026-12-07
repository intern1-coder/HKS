# Security and data

## Access

- Supabase Auth, email + password created by the owner [D17]; no public sign-up.
- The API verifies the access token on every call and loads the profile; inactive users get 401.
- The browser has no database access (RLS on, no policies for browser roles).
- Website enquiry endpoint: Turnstile check, 5 requests per IP per hour, size limits, stores a
  hash of the IP only.

## Permissions

| Permission | owner | sales | office | accountant |
|---|---|---|---|---|
| `quotations.view` | ✓ | ✓ | ✓ | ✓ |
| `quotations.edit` (create, edit, confirm, cancel unapproved) | ✓ | ✓ | ✓ | |
| `quotations.approve` | ✓ | ✓ | [D16] | |
| `quotations.cancel_approved` | ✓ | | | |
| `deliveries.edit` (weights, loaded, deliver) | ✓ | ✓ | ✓ | |
| `bills.issue` | ✓ | ✓ | ✓ | |
| `bills.cancel` | ✓ | | | |
| `catalog.edit` | ✓ | | ✓ | |
| `enquiries.manage` | ✓ | ✓ | ✓ | |
| `exports.view` | ✓ | | ✓ | ✓ |
| `settings.edit`, `users.manage` | ✓ | | | |

The list lives in `packages/core/permissions.ts`; the UI hides what the API would refuse.
Owner cannot deactivate themselves or remove the last active owner.

## Data

- Customer names and phones are personal data: staff only, never on the website, never in logs.
- Secrets only in host environment variables; `.env.example` lists names only.
- Backups: Supabase daily backups (paid plan) + weekly CSV export to a private bucket.
- Bills and approved quotations are never auto-deleted.
- Audit: `quotation_events` is insert-only.
