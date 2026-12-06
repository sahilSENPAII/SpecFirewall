# Demo ADR fixtures

These five ADRs are synthetic sample data for the SpecFirewall demo. They are mirrored as pages labelled `adr` in the demo Confluence space. Keep the wording identical in both places: the exact-quote validator checks citations against this text.

| ADR | Topic | Applies to | Mainly checked by |
| --- | --- | --- | --- |
| ADR-001 | Checkout publishes events, no ledger writes | `services/checkout/**` | Tier 1 (import, raw SQL on ledger_entries, required publish_event) and Tier 2 |
| ADR-002 | Idempotency key on every payment handler | `services/payments/**` | Tier 1 (required call) |
| ADR-003 | Parameterized SQL only | `services/**` | Tier 1 (SQL string building) |
| ADR-004 | Approved HTTP clients and gateway access | `services/**` | Tier 1 (banned packages, forbidden import path) |
| ADR-005 | No synchronous payments calls from checkout | `services/checkout/**`, `services/payments/**` | Tier 2 (semantic) |
