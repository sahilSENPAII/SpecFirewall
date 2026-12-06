# ADR-005: Checkout never waits synchronously on payments

- Status: Accepted
- Owner: Checkout team
- Applies to: `services/checkout/**`, `services/payments/**`
- Sample data: synthetic ADR for the SpecFirewall demo

## Context

During a payments slowdown, checkout requests piled up waiting on synchronous calls to the payments service, and the checkout page went down with it.

## Decision

The checkout request path must never make a synchronous call to the payments service; checkout and payments communicate through events.

## Rules

1. Checkout handlers must not call payments service HTTP endpoints while serving a customer request.
2. Any synchronous call between services outside the request path must set a timeout of 2 seconds or less.

## Consequences

A payments outage degrades checkout to a pending state instead of taking it down. Customers see payment status update asynchronously.
