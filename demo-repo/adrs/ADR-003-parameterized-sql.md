# ADR-003: All SQL uses parameterized queries

- Status: Accepted
- Owner: Data Platform team
- Applies to: `services/**`
- Sample data: synthetic ADR for the SpecFirewall demo

## Context

A past incident traced a data leak to an order search query built by string formatting. Reviews did not catch it consistently.

## Decision

SQL statements must be parameterized and must never be built by string interpolation or concatenation of request data.

## Rules

1. Python code must pass values as parameters to db.execute(sql, params) and must not build SQL with f-strings, % formatting, .format() or + concatenation.
2. TypeScript code must pass values as parameters to db.query(sql, params) and must not build SQL with template literals or + concatenation.

## Consequences

Queries are safe from SQL injection by construction. Some dynamic filters need a small query builder instead of string assembly.
