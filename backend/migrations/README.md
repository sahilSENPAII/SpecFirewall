# Database migrations

Add versioned SQL migrations here after the team freezes the table and column contract. The initial schema targets `compiled_adrs`, `preflight_contracts`, `verification_runs` (including a `commit_sha` lookup index), and `waiver_audit_log`. Waiver writes must serialize access to the chain head.

## Draft for migration 003

Review this draft with the compiler and contract builder owners before turning it into migration SQL.

| Table | Proposed columns |
| --- | --- |
| `compiled_adrs` | `adr_page_id text` (primary key), `confluence_version text`, `title text`, `owner_account_id text`, `module_patterns text[]`, `compiled_rules_json jsonb`, `raw_text_hash text`, `updated_at timestamptz` |
| `preflight_contracts` | `contract_id uuid` (primary key), `jira_issue_key text`, `epic_key text` (nullable), `resolved_adr_ids text[]`, `owner_map_json jsonb`, `contract_markdown text`, `created_at timestamptz` |

The compiler can look up the current ADR by page ID and compare its text hash before recompiling. The contract builder can keep multiple contracts per issue and retrieve the latest using an index on `(jira_issue_key, created_at DESC)`. Confirm whether the contract needs to persist structured governing rules and owners for later reads alongside the rendered Markdown.

