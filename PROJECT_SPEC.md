# Project specification (summary)

**Lakshmi Enterprises** (formerly Hare Krishna Steel), Mysuru: wholesale and retail stainless
steel trader (SS pipes, rods, sheets, fittings, railing pillars, glass railing, gates, HPL sheets,
buffing, SS furniture).

## What we build
1. **Staff app**: installable PWA for Android, iPhone and desktop. Catalog with images to show
   customers; quotations with unit-aware quantities; review and confirm; PDF; edit; approve with
   server timestamps; delivery to-do with kg.gm weights and loading slip; bills from approved
   quotations; 15-day auto-delete of unapproved quotations; website enquiries inbox; works online
   with an offline fallback on weak networks.
2. **Marketing website**: products and categories from the same catalog (no prices), company
   story, Indian steel industry guide, light Marwadi touch, request-a-quote form into the app.

## Inputs and outputs
- Inputs: catalog data and photos (owner/office), quotations (staff), weights at delivery,
  enquiries (website visitors).
- Outputs: quotation PDF, loading slip PDF, bill PDF, accountant CSV, push notifications.

## Constraints
Single developer; no app stores; INR with Indian number format; IST; stock tracked elsewhere;
low monthly cost; PDF formats supplied later by the owner.

## Stack
Same as the team's other project (ADR 0005): React + TypeScript + Vite (staff PWA and website),
Tailwind + shadcn/ui, FastAPI (Python 3.12+), PostgreSQL 16 + SQLAlchemy + Alembic, S3-compatible
storage (MinIO locally), Procrastinate jobs, Docker Compose, `uv` and npm, pytest, Vitest,
Playwright. Details and reasons:
`docs/ARCHITECTURE.md`, `docs/adr/`.

## Where to read next
| Need | File |
|---|---|
| Requirements (FR/NFR IDs) | `docs/PRD.md` |
| Open and accepted decisions | `docs/00-decisions.md` |
| Build order and exit gates | `plans/IMPLEMENTATION.md` |
| How to test each milestone | `tests/README.md` |
