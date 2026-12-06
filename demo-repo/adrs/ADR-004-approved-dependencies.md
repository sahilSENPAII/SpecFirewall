# ADR-004: Approved HTTP clients and payment gateway access

- Status: Accepted
- Owner: Platform Engineering team
- Applies to: `services/**`
- Sample data: synthetic ADR for the SpecFirewall demo

## Context

Different HTTP clients behave differently on timeouts and retries, and direct gateway SDK calls spread card handling across the codebase.

## Decision

Services must use the approved HTTP clients, and only the payments gateway module may talk to the card payment provider.

## Rules

1. Python services must use httpx and must not add the requests package.
2. TypeScript services must use the built-in fetch through paymentsHttpClient and must not add the axios package.
3. Only files under services/payments/typescript/gateway/ may import the stripe package.

## Consequences

Timeout and retry behaviour is consistent across services. Card data handling stays inside one module that is easier to audit.
