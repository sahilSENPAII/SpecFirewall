# API contracts (initial draft)

These payloads are the shared starting point for backend and Forge work. Review column names, required fields, and enum values together, then freeze the contract before parallel implementation. Do not treat this draft as a released API.

## `POST /compile-adr`

Request: `page_id`, `version`, `title`, `body_text`, `owner_account_id`.

Response: `status` (`compiled` or `cached`), `tier1_count`, `tier2_count`, `rejected_quotes`.

## `POST /contract`

Request: `issue_key`, `epic_key`, `adr_pages[]`, `owner_map`.

Response: `contract_id`, `contract_markdown`, `governing_rules[]`, `owners[]`.

## `POST /verify-diff`

Request: `issue_key`, `source` (`mcp_ide`, `bitbucket_pr`, or `judge_sim`), `unified_diff`, optional `pr_id`, optional `commit_sha`.

Response: `run_id`, `status` (`PASS`, `BLOCKED`, `NEEDS_REVIEW`, or `OVERRIDDEN`), `violations[]`, `needs_review[]`, `tier2_status`, `latency_ms`.

## `GET /verdict/{commit_sha}`

Response `200`: the latest verification run for the commit (by `created_at`): `run_id`, `status` (`PASS`, `BLOCKED`, `NEEDS_REVIEW`, or `OVERRIDDEN`), and `violations[]` (from `violations_json`). A cache miss may trigger a recomputation at the caller/orchestrator boundary; merge-time code should normally read the cached verdict.

Errors: `404` with `{"detail": "no verdict for commit"}` when no run exists for the commit; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## `POST /waiver`

Request: `run_id`, `adr_page_id`, `approver_account_id`, `reason`.

Response `200`: `waiver_id`, `prev_hash`, `entry_hash`, and `chain_valid` (result of re-verifying the whole waiver chain after the append).

Errors: `404` with `{"detail": "no verification run with this run_id"}` when `run_id` is not a known verification run (including a value that is not a UUID); `422` when a request field is missing; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## `POST /a2a/rpc`

A2A 1.0 JSON-RPC `message/stream` request. The response streams progress events and ends with the generated contract. Exact JSON-RPC envelopes and event schemas remain to be specified.

