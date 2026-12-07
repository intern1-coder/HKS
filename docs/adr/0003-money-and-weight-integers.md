# ADR 0003: Money in paise, weight in grams

Status: Accepted (2026-12-07, devvvv)

## Context
Quotation and bill totals must match to the paisa on screen, PDF and database. JavaScript
numbers are binary floats.

## Decision
Store and transmit money as integer **paise** (`bigint` in Postgres, safe integers in JSON) and
weight as integer **grams**. Multiply with integers, round half up once per line. Format only for
display (`₹1,23,456.00`, `12.345 kg`). CSV exports write rupees with 2 decimals.

## Consequences
No float bugs; simple tests with exact expected values. Every input field converts on entry
(`parseRupees`, `parseKgGm`) and rejects more precision than allowed.
