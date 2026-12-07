# Go-live and UAT (staff app, step 7)

## Before the pilot
- Production API, worker and PostgreSQL running (D33), backups on and a restore tested, S3 bucket
  for images, staff domain live with HTTPS; Sentry on.
- Real catalog loaded by owner and office: categories, products, sizes, default rates, photos.
- Settings filled: company name, address, phones, terms [D27]; quotation and bill formats in
  place, or placeholders accepted in writing by the owner [D30, D31].
- User accounts for every staff member with the right role.
- Every staff phone has the app installed (printed install card); notifications allowed.
- Short training (30 min): new quotation, review/confirm/share, approve, deliveries and weights,
  bill, what the connection chip means.

## Pilot (2 weeks)
- Every quotation is made in the app; the paper book is kept in parallel as a backup.
- Loading staff work only from the loading slip.
- Daily 5-minute check with the owner: problems, wrong items, slow screens. Log in `PROGRESS.md`.
- Count wrong or missed items per week and compare with the two weeks before.

## Sign-off
- Owner confirms in writing (recorded in `PROGRESS.md`) that the app replaces the paper book.
- Backup restore rehearsed once on a copy; result recorded.
- Paper book retired.

## Website launch (after C6)
- Domain points to the pre-rendered `frontend/web` build; Google Business profile links to it.
- A real enquiry from a phone reaches the staff inbox and push arrives.
