# Testing rules (mandatory for every contributor and every AI agent)

One milestone at a time: **build it, test it, record the evidence, then move on.** No work on
the next milestone starts while the current one has a failing or untested case.

## A milestone is done only when
1. Its automated tests are written and pass: unit (`tests/unit`), integration
   (`tests/integration`), end to end (`tests/e2e/*`) as listed for it in `tests/cases/`.
2. Every case for that milestone in `tests/cases/PHASE_*.md` is marked **Pass** with evidence
   (command output summary, screenshot path, or local URL + device).
3. Its items in `tests/UAT_CHECKLIST.md` are ticked on a real Android phone and a real iPhone
   where the checklist says so.
4. `PROGRESS.md` has an entry with the exact commands, results, failures and next step.
5. `traceability.csv` has the milestone's FR IDs moved to `Done` with the evidence.
6. The exit gate in `plans/IMPLEMENTATION.md` is met.
7. Every error fixed during the milestone has an entry in `docs/LESSONS_LEARNED.md`.
8. The branch passed the test-before-merge gate below.

## Test before merge
Agents never open pull requests; work is pushed to a feature branch and handed over by name.
1. Agent check: runs the milestone's automated tests on the branch's latest commit, confirms the
   change matches the milestone and exit gate, updates the cases, and sends the developer a short
   report (branch name, pass/fail counts, failing IDs, manual items left).
2. Developer check: runs the branch locally and opens it on desktop and on a real Android phone
   and iPhone over the same Wi-Fi, does the milestone's UAT items and manual cases, and records
   the evidence in `PROGRESS.md`. Development is local only (D54); checks that need a hosted
   HTTPS URL are marked "Deferred to deployment phase" and do not block the milestone.
3. The developer merges the branch only after both checks pass. Agents never merge. Nothing untested reaches `main`.

## Never
- Never mark a case Pass without running it. Never reuse results from an earlier run if any file
  changed since.
- Never skip, delete, weaken or mark `.skip`/`.only` a test to get green. A wrong test is fixed
  in its own commit with the reason.
- Never test against production data or the production database. Synthetic fixtures only.
- Never call live external services in tests or CI (cloud storage, push services, Turnstile):
  use the local Docker Compose stack (PostgreSQL, SeaweedFS) and mocks.

## Writing tests
- Write the cases in `tests/cases/` **before** the code for the milestone. Expected results come
  from `docs/PRD.md` and `docs/BUSINESS_RULES.md`, never from what the code happens to do.
- Every FR ID in the milestone has at least one case; every 403/409 rule in `docs/API.md` has a
  negative case.
- Money and weight cases state exact paise and grams.
- A bug found later gets a new case ID before it is fixed.

## Failing or blocked
- **Fail**: fix, re-run only the failing cases while fixing, then run the milestone's full set
  once before marking done.
- **Blocked** (waiting for an open decision or a PDF format): mark the case Blocked with the
  decision ID. The milestone may close only if the safe default is tested and the project lead
  approves in writing in `PROGRESS.md`.

How an agent runs all this step by step: `tests/AGENT_RUNBOOK.md`.
