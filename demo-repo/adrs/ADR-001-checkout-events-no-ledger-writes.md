# ADR-001: Checkout publishes events instead of writing to the ledger

- Status: Accepted
- Owner: Payments Platform team
- Applies to: `services/checkout/**`
- Sample data: synthetic ADR for the SpecFirewall demo

## Context

The checkout service used to insert rows into the payments ledger directly. Two services writing the same table caused double-counted entries during retries, and the ledger schema could not change without breaking checkout.

## Decision

Checkout services must publish an OrderPlaced event and must never write to the ledger_entries table directly.

## Rules

1. Checkout code must call publish_event("OrderPlaced", ...) once an order is confirmed.
2. Checkout code must not import the payments.ledger module.
3. Checkout code must not run SQL that inserts into, updates or deletes from ledger_entries.

## Consequences

The payments service is the only writer of ledger_entries. Checkout can be deployed without coordinating ledger schema changes. Ledger updates become eventually consistent, typically within a few seconds.
