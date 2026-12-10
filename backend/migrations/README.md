# Database migrations

Add versioned SQL migrations here after the team freezes the table and column contract. The initial schema targets `compiled_adrs`, `preflight_contracts`, `verification_runs` (including a `commit_sha` lookup index), and `waiver_audit_log`. Waiver writes must serialize access to the chain head.

## Migration 003: ADRs and preflight contracts

Apply `003_adr_contracts.sql` after `001` and `002`. The writer supplies the contract UUID. Existing verification runs and runs without a contract can leave `verification_runs.contract_id` null.

`compiled_adrs` stores the current compiled ADR per Confluence page ID. Compare its integer `confluence_version` with the rule snapshot’s `adr_version` to detect stale contracts.

`preflight_contracts.governing_rules_json` stores a build-time snapshot. Each rule contains `rule_id`, `adr_page_id`, `adr_version`, `tier`, `severity`, `rule`, and the exact ADR `quote`. `owner_map_json` maps each ADR page ID to `account_id`, `display_name`, and `team`. Keep previous contracts so runs can reference the version they used. The `(jira_issue_key, created_at DESC)` index supports finding the latest contract for an issue.

## Migration 004: run filters

Apply `004_run_filters.sql` after `003`. It adds the `(status, source, created_at DESC)` index on `verification_runs` for `GET /runs` and `GET /compliance/summary`.
