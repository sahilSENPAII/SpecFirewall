# ADR-002: Every payment handler checks an idempotency key

- Status: Accepted
- Owner: Payments Platform team
- Applies to: `services/payments/**`
- Sample data: synthetic ADR for the SpecFirewall demo

## Context

Clients retry payment requests on timeouts. Without a guard, a retried request can charge a customer twice.

## Decision

Every payment handler must call verifyIdempotencyKey before creating, capturing or refunding a payment.

## Rules

1. The functions createPayment, capturePayment and refundPayment must call verifyIdempotencyKey(request.idempotencyKey) before any call to the payment gateway.
2. A handler must return the stored result, without calling the gateway again, when verifyIdempotencyKey reports a duplicate key.

## Consequences

Retries are safe for clients. Each handler performs one extra key lookup per request.
