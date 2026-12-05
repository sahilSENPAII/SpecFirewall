# Database migrations

Add versioned SQL migrations here after the team freezes the table and column contract. The initial schema targets `compiled_adrs`, `preflight_contracts`, `verification_runs` (including a `commit_sha` lookup index), and `waiver_audit_log`. Waiver writes must serialize access to the chain head.

