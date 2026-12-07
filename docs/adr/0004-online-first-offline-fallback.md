# ADR 0004: Online-first with a device-measured offline fallback

Status: Accepted (2026-12-07, devvvv)

## Context
The shop has internet and the app is used online. Occasionally staff are where the signal is
very weak. The owner asked that the network strength be checked; a server cannot see a device's
signal, only whether requests arrive.

## Decision
- The device measures its connection (`navigator.onLine`, Network Information API where
  supported, and a `/api/health` latency probe every 30 s) and classifies it `good`, `weak` or
  `offline` (thresholds in `frontend/shared`).
- Only in `offline`: catalog and recent quotations come from cache; new quotations and draft
  edits go to an IndexedDB outbox with client UUIDs and a provisional number.
- Confirm, approve, weights, deliver and bills require the server.
- Sync replays the outbox through the idempotent `PUT /quotations/{id}`; stale `version` →
  `409 version_conflict` → user picks a version on the Sync screen.

## Consequences
Extra milestone (B7) and test cases; backend must be idempotent and versioned from A4 onwards.
iPhone has no Background Sync, so the outbox flushes when the app is next opened online.
