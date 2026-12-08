# Architecture decision records

One file per significant technical decision: status, context, options, decision, consequences.
A stack change needs a new ADR before code. Business decisions live in `../00-decisions.md`.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-pwa-not-native.md) | Installable PWA instead of Flutter / React Native | Accepted |
| [0002](0002-stack.md) | Next.js + Supabase + Drizzle monorepo | Superseded by 0005 |
| [0003](0003-money-and-weight-integers.md) | Money in paise, weight in grams | Accepted |
| [0004](0004-online-first-offline-fallback.md) | Online-first with device-measured offline fallback | Accepted |
| [0005](0005-team-stack.md) | Team stack: React + Vite, FastAPI, PostgreSQL, S3, Procrastinate, Docker Compose | Accepted |
| [0006](0006-hosting-vercel-and-backend-host.md) | Front ends on Vercel, backend on a separate container host (hosts are examples) | Deferred to deployment phase (D54) |
| [0007](0007-pdf-weasyprint.md) | PDFs rendered on the server from HTML/CSS with WeasyPrint | Accepted |
| [0008](0008-seaweedfs-local-storage.md) | SeaweedFS instead of MinIO for local S3 storage | Accepted (D53) |
