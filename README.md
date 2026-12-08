# Lakshmi Enterprises: staff app and website

Quotation and billing app for staff (installable on Android and iPhone, no app stores) and a
marketing website for Lakshmi Enterprises (formerly Hare Krishna Steel), Mysuru.

> **Status: planning only.** This repository holds the specification, decisions, delivery plan
> and test plan. There is no application code yet. Current state: `PROGRESS.md`.

## How it works

1. Staff show customers the product catalog on the phone.
2. A salesperson builds the quotation in the app (pieces, sheets with size, pipes in 12/20 ft
   lengths, rates), shows the review screen, confirms, and shares the PDF.
3. The quotation can be edited later; once agreed it is **approved** (server-stamped time) and
   the staff take the items out in front of the customer.
4. A **bill** draft is made from the approved quotation and changed to match what is actually
   taken; pipes and rods are weighed (kg.gm).
5. After a final check of items and quantities, the bill is issued. Walk-in customers can get a
   direct bill with no quotation. Unapproved quotations are deleted after 15 days.
6. Website visitors browse products and request a quotation; it lands in the app's inbox.

## Start here

| You are | Read |
|---|---|
| Any developer or AI agent | `CLAUDE.md`, then `.claude/rules/` |
| Planning the next piece of work | `PROGRESS.md`, `plans/IMPLEMENTATION.md`, `plans/phases/` |
| Testing a milestone | `tests/README.md`, `tests/AGENT_RUNBOOK.md` |
| Checking a business rule | `docs/BUSINESS_RULES.md`, `docs/00-decisions.md` |

## Stack

React + TypeScript + Vite (staff PWA and website), FastAPI (Python 3.12+), PostgreSQL 16 +
SQLAlchemy + Alembic, S3-compatible storage (SeaweedFS locally), Procrastinate,
Docker Compose, `uv` and npm. Reasons: `docs/adr/0005-team-stack.md`.

## Repository layout

```
.claude/rules/  git workflow, testing and lessons-learned rules
docs/           decisions, PRD, architecture, database, API, business rules, screens, exports, security, design, catalog, ADRs
plans/          implementation plan, phases (A backend, B staff app, C website), testing, deployment, go-live, acceptance cases
tests/          test cases per phase, agent runbook, UAT checklist (code folders come later)
docs/pdf/       quotation and bill PDF templates and their layout specs
backend/ frontend/ infra/   created in milestone P0
```
