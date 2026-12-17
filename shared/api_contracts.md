# API contracts (v1, frozen 2026-12-07)

Agreed by Sahil and Anurag on 2026-12-07. Any change after this needs both Sahil and Anurag to agree and gets a dated entry under **Changes** at the end of this file. `POST /a2a/rpc` is not frozen yet; its envelopes are specified in Phase 4.

Base URL: `https://specfirewall.onrender.com` (Render Free). A Forge `scheduledTrigger` (`fiveMinute`) calls `GET /health` to keep it awake, so the merge check never hits a cold start.

## Authentication

Every route except `GET /health` requires a Forge Invocation Token (FIT). Forge Remote sends it when the app calls the backend with `invokeRemote("specfirewall-backend", ...)`, as `Authorization: Bearer <token>`. The backend checks that the token header has `alg` `RS256` and a string `kid`, and verifies the signature against Forge's JWKS (`https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json`, fetched with a 3 second timeout and cached). It requires the `iss`, `aud`, `exp` and `app` claims, and checks the issuer `forge/invocation-token`, the audience and `app.id` (each must be in `FORGE_APP_IDS`, a comma-separated list of app ARIs; when it is unset, the older single `FORGE_APP_ID` is read, and the default is the SpecFirewall app `ari:cloud:ecosystem::app/c905dd88-58e5-4d6c-8199-88f86ca0ad84`), and the expiry with 10 seconds of leeway for clock difference. `app.installationId` must be in `FORGE_INSTALLATION_IDS`, a comma-separated list of installation ARIs (`ari:cloud:ecosystem::installation/<uuid>`). `FORGE_ROUTE_SCOPES` limits an app to certain routes: semicolon-separated `<app ari>=<route>` entries, where the route is the path as written in this file (for example `/compile-adr` or `/verdict/{commit_sha}`), one entry per route. An app with at least one entry may call only its listed routes; an app with no entry may call every route.

Errors:
- `401` with `{"detail": "invalid forge invocation token"}` when the header is missing or the token fails any check, including an installation that is not in the list. Direct calls without `invokeRemote` (for example `curl`) get this `401` on every route except `/health`.
- `403` with `{"detail": "route not allowed for this app"}` when the token is valid but `FORGE_ROUTE_SCOPES` does not list the route for its app.
- `503` with `{"detail": "forge authentication is not configured"}` when the app list or `FORGE_INSTALLATION_IDS` is empty.
- `503` with `{"detail": "forge signing keys unavailable"}` when the JWKS cannot be fetched.

## `POST /compile-adr`

Request: `page_id`, `version` (integer, the Confluence page version), `title`, `body_text`, `owner_account_id`.

Response: `status` (`compiled` or `cached`), `tier1_count`, `tier2_count`, `rejected_quotes`.

The response is `cached`, with the stored rule counts and `rejected_quotes` 0, and no model is called, when the stored `confluence_version` is higher than `version` (a stale request, nothing is written) or when `compiled_adrs` already has the page with the same SHA-256 of `body_text`. For the same body under a higher `version`, the row's `confluence_version`, `title`, `owner_account_id`, `updated_at` and each rule's `adr_version` are updated without recompiling. Otherwise Tier 1 and Tier 2 compile the text. A Tier 2 rule is kept only if its `quote` appears in `body_text` after collapsing whitespace on both sides; rejected rules are dropped and counted in `rejected_quotes`. The page's row is upserted with `compiled_rules_json` as `{"rules": [...]}`, each rule with `rule_id` (`<page_id>-T<tier>-R<n>`), `adr_page_id`, `adr_version`, `tier`, `severity` (`BLOCK` or `WARN`), `rule` and `quote` (Tier 1 rules may carry extra fields), and `module_patterns` as the union of the kept Tier 2 rules' path globs. The upsert never replaces a row with a higher `confluence_version`; if a newer version was stored while this one compiled, nothing is written and the response is `cached` with the stored counts.

Errors: `503` with `{"detail": "llm unavailable"}` when Groq and Gemini both fail, and nothing is written; `422` when a field is missing or `version` is not an integer; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## `POST /contract`

Request: `issue_key`, `epic_key` (optional), `adr_pages[]`, `owner_map`. Each `adr_pages[]` entry is `{"page_id", "title", "version", "url"}` with `version` an integer. `owner_map` is keyed by ADR page ID: `{"<page_id>": {"account_id", "display_name", "team"}}`; a page without an entry is shown with owner "not listed".

Response: `contract_id`, `contract_markdown`, `governing_rules[]`, `owners[]`.

- `governing_rules[]` is a snapshot of the `compiled_adrs` rules of the listed pages, in page order, in the governing rule shape (Tier 1 rules keep their extra fields), with `adr_version` set to the page's `confluence_version`. A later recompile does not change an existing contract.
- `owners[]` is `owner_map` as a list: `{"adr_page_id", "account_id", "display_name", "team"}`.
- `contract_markdown` is built without a model call: a title with the issue key, one section per compiled ADR (title, Confluence link, owner and version) listing each rule's severity, rule and verbatim quote as a blockquote, a "Not yet compiled" list for listed pages that have no `compiled_adrs` row, and a "Before you open a PR" checklist of the `BLOCK` rules.
- A page that is not compiled yet does not fail the request; it appears under "Not yet compiled" and in `resolved_adr_ids`. Duplicate pages are kept once.
- Each call stores a `preflight_contracts` row. `POST /verify-diff` uses the latest contract for the issue and sets `contract_id` on the run.

Errors: `422` when a field is missing or has the wrong type; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## `GET /contract/{issue_key}/latest`

Response `200`: the newest `preflight_contracts` row for the issue (by `created_at`): `contract_id`, `issue_key`, `epic_key`, `contract_markdown`, `governing_rules[]`, `owners[]` (the same shapes as `POST /contract`) and `created_at` (ISO 8601).

Errors: `404` with `{"detail": "no contract for issue"}`; `503` when the database is not configured or unreachable, as for `GET /verdict`.

## `POST /verify-diff`

Request: `issue_key`, `source` (`mcp_ide`, `bitbucket_pr`, or `judge_sim`), `unified_diff`, optional `pr_id`, optional `commit_sha`. The Bitbucket merge check sends `pr_id` as `{workspace}/{repository}#{id}` (the destination repository's full name), so PR IDs from different repositories stay apart; older runs hold the bare PR ID.

Response: `run_id`, `status` (`PASS`, `BLOCKED`, `NEEDS_REVIEW`, or `OVERRIDDEN`), `violations[]`, `needs_review[]`, `tier2_status`, `latency_ms`.

Errors: `422` with `{"detail": "invalid unified diff: ..."}` when added code sits outside a valid hunk or the text is not a unified diff, so unchecked code never gets a `PASS`; nothing is stored. `422` when a field is missing.

### Tier 2 model outage

- If Groq and Gemini both fail (`LLMUnavailable`), Tier 1 checks still run and still block on their own violations.
- A run is never `BLOCKED` just because the model is down. `tier2_status` is `TIER2_UNAVAILABLE` and the final `status` comes from Tier 1 alone.
- `tier2_status` values: `OK`, `TIER2_UNAVAILABLE`, or `SKIPPED` (no Tier 2 rules apply).

## Tier 1 rule kinds

A Tier 1 rule in `compiled_rules_json` or `governing_rules_json` has the governing rule fields (`rule_id`, `adr_page_id`, `adr_version`, `tier` 1, `severity`, `rule`, `quote`) plus `kind` and the fields of that kind below; `compile_tier1` emits exactly these. `calls_schema` checks the three kinds below and ignores any other `kind` (the import and path kinds belong to `diff_imports`). `paths` are globs matched against the repo-relative file path with `fnmatch`, where `*` also matches `/` and a leading `**/` also matches at the repo root. Only added lines are judged.

- `required_call`: `{"kind": "required_call", "functions": ["createPayment", "capturePayment", "refundPayment"], "call": "verifyIdempotencyKey", "before": ["gateway.charge", "gateway.capture", "gateway.refund"], "paths": ["services/payments/**"]}`, with `before` optional. In a matching `.py` or `.ts` file, every function named in `functions` that has an added line must call `call` in its body; when `before` is given, that call must come before the first call to any name in `before`. A function is judged only when its whole definition is in the hunk: for Python, a later line in the hunk must return to the `def`'s indentation, unless the file is new.
- `raw_sql`: `{"kind": "raw_sql", "calls": ["db.execute", "db.query"], "paths": ["services/**"]}`. In a matching `.py` or `.ts` file, a call on an added line to a name in `calls` is flagged when its first argument is built dynamically: in Python an f-string with a placeholder, `%` formatting, `.format()` or `+`; in TypeScript a template literal with `${}` or `+`. A literal with separate parameters passes. Only the argument expression is checked, not a variable assigned earlier.
- `schema_break`: `{"kind": "schema_break", "paths": ["**/migrations/*.sql"]}`. An added line in a matching `.sql` file is flagged when it contains `DROP TABLE`, `DROP COLUMN`, `RENAME COLUMN`, `RENAME TABLE`, `RENAME TO` or `ALTER COLUMN <name> TYPE` (or `SET DATA TYPE`), in any case, ignoring `--` comments.

A name in `functions` matches a function, method or arrow-function variable of that name. A name in `call`, `before` or `calls` matches a call whose callee is that name or ends with `.` and that name, so `db.execute` matches `self.db.execute(...)`. Python is parsed with `ast` and TypeScript with tree-sitter; unchanged context at a hunk's edges is dropped until the code parses, and a hunk that still does not parse is skipped.

- `forbidden_import` uses `module` and optional `language` (python or typescript) and `except_prefix` (an allowed directory ending in /). ADR-001 covers payments.ledger in checkout. ADR-004 exempts the gateway directory for stripe.
- `banned_package` uses `module` and `language`. ADR-004 checks Python requests and TypeScript axios imports and added declarations in requirements*.txt and visible package.json dependency sections. Both kinds use `paths` and include submodules.

Each finding has `rule_id`, `adr_page_id`, `severity` and `quote` from the rule, `file`, `line` (the new-file line of the definition, call, import, dependency or migration) and a one-sentence `message`.

## `GET /verdict/{commit_sha}`

Response `200`: the latest verification run for the commit (by `created_at`): `run_id`, `status` (`PASS`, `BLOCKED`, `NEEDS_REVIEW`, or `OVERRIDDEN`), and `violations[]` (from `violations_json`). `violations[]` also contains the run's needs-review items, marked with `citation_valid: false`. A cache miss may trigger a recomputation at the caller/orchestrator boundary; merge-time code should normally read the cached verdict.

Errors: `404` with `{"detail": "no verdict for commit"}` when no run exists for the commit; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## `GET /runs`

Query: optional `status` (`PASS`, `BLOCKED`, `NEEDS_REVIEW` or `OVERRIDDEN`), optional `source` (`mcp_ide`, `bitbucket_pr` or `judge_sim`), optional `issue_key`, and `limit` (default 20, 1 to 100). Filters combine with AND.

Response `200`: a JSON array of runs, newest first, each with `run_id`, `source`, `pr_id`, `jira_issue_key`, `commit_sha`, `status`, `tier2_status`, `latency_ms`, `created_at`, `violation_count` (findings in the run, not counting needs-review items) and `blocking_adr_page_ids` (the distinct, sorted ADR page IDs with a `BLOCK` finding that is not a needs-review item).

Errors: `422` for a `status` or `source` outside those values or a `limit` out of range; `503` as for `GET /verdict`.

## `GET /compliance/summary`

Query: `days` (default 7, 1 to 90). The window is the last `days` days by `created_at`.

Response `200`:
- `days`, `total_runs`.
- `by_status` and `by_source`: counts for every status and source, with zeros included, by each run's current status.
- `needs_review_rate` and `tier2_unavailable_rate`: the share of runs with status `NEEDS_REVIEW` and with `tier2_status` `TIER2_UNAVAILABLE`, from 0 to 1, and 0 when there are no runs.
- `latency_p50_ms` and `latency_p95_ms`: `percentile_cont` over `latency_ms`, or `null` when there are no runs.
- `top_adr_pages`: up to 5 `{"adr_page_id", "title", "block_findings"}` ordered by `BLOCK` findings, with `title` from `compiled_adrs` or `null` when the page is not compiled.
- `top_rules`: up to 5 `{"rule_id", "adr_page_id", "block_findings"}` ordered the same way.
- `waiver_count`: waivers created in the window.
- `chain_valid`: the result of re-verifying the whole waiver chain.

`BLOCK` findings exclude needs-review items (`citation_valid: false`).

Errors: `422` for `days` out of range; `503` as for `GET /verdict`.

## `POST /waiver`

Request: `run_id`, `adr_page_id`, `approver_account_id`, `reason`.

Response `200`: `waiver_id`, `prev_hash`, `entry_hash`, `chain_valid` (result of re-verifying the whole waiver chain after the append), and `status`, the run's status after the waiver. A `BLOCKED` or `NEEDS_REVIEW` run becomes `OVERRIDDEN` once every ADR page with a `BLOCK` or needs-review finding in the run has a waiver; until then, and for any other status, `status` is unchanged. The status change is in the same transaction as the append, and `GET /verdict/{commit_sha}` returns it from then on.

Errors: `404` with `{"detail": "no verification run with this run_id"}` when `run_id` is not a known verification run (including a value that is not a UUID); `422` when a request field is missing; `503` when `DATABASE_URL` is not set, or with `{"detail": "database unavailable"}` when the database is unreachable.

## Bitbucket merge check (`on-merge`)

The Required merge check calls `GET /verdict/{commit_sha}` and acts on the result. Status values are exactly `PASS`, `BLOCKED`, `NEEDS_REVIEW`, and `OVERRIDDEN`.

- `200` `PASS`: allow.
- `200` `OVERRIDDEN`: allow. A valid waiver exists for the run.
- `200` `BLOCKED`: block, and show the violations with their ADR citations.
- `200` `NEEDS_REVIEW`: block until a waiver makes the run `OVERRIDDEN`.
- `404`: block with "verification pending, wait for the push check or re-push".
- `401`: block with "backend rejected the Forge token (configuration error)". `FAIL_OPEN` does not apply.
- `503`, any other `5xx`, a timeout, or an unreachable backend: block with "SpecFirewall backend unavailable, retry shortly". Waivers cannot be used here because they need the database. This includes the two Forge authentication `503` cases.

## `FAIL_OPEN` break-glass

- Enabled by the Forge variable `FAIL_OPEN=true`. Changing it needs a redeploy.
- Applies only to the backend-unavailable case (`503`, any other `5xx`, no answer within 10 seconds, or a backend that Forge cannot reach). It never overrides a `PASS`, `BLOCKED`, `NEEDS_REVIEW`, `OVERRIDDEN`, `401`, or `404` that the backend returns.
- During an outage the check cannot read earlier verdicts, so the override also allows a pull request that was `BLOCKED` or `NEEDS_REVIEW` before. Check the pull request comment before merging.
- Every merge allowed because of `FAIL_OPEN` is written to Forge storage (KVS) and Forge logs, which still work when the backend and database are down.
- Switching `FAIL_OPEN` on and off is also recorded, with the time and who switched it.

## `POST /a2a/rpc`

The Forge-authenticated `POST /a2a/json-rpc` endpoint accepts A2A 1.0 `SendStreamingMessage` and `SendMessage` for Jira work-item invocations. Configure `A2A_JIRA_SITE` with the Jira hostname and allow the endpoint in the site app's route scopes. The agent reads Jira and Confluence with the Forge user token and saves the contract before returning its markdown as an agent message. Streaming uses a single terminal message. Owner resolution awaits the shared Teamwork Graph client.

The Jira issue panel reads `/contract/{issue_key}/latest` and `/runs`. Waiver approval also requires site-app access to `/verdict/{commit_sha}` and `/waiver`. The resolver verifies issue access, the current verdict and the approver's live ADR ownership or Jira administrator permission before submitting an approval.

## Changes

- 2026-12-07: v1 frozen by Sahil and Anurag.
- 2026-12-07: every route except `GET /health` requires a Forge Invocation Token and returns `401` without a valid one (see Authentication). Agreed by Sahil and Anurag.
- 2026-12-08: `POST /waiver` returns the run's `status` and sets the run to `OVERRIDDEN` once every ADR page with a `BLOCK` or needs-review finding has a waiver. Agreed by Sahil and Anurag.
- 2026-12-08: FIT check combined from Sahil's and Anurag's drafts; verdict violations include needs-review items.
- 2026-12-09: `POST /compile-adr` `version` is an integer, matching `compiled_adrs.confluence_version`, and the endpoint's caching, quote check, stored rule shape and `503` "llm unavailable" are documented. Agreed by Sahil and Anurag.
- 2026-12-11: `POST /compile-adr` never overwrites a higher stored `confluence_version` (stale requests get `cached`), and the same body under a higher version updates the version without recompiling. Authentication accepts several apps through `FORGE_APP_IDS` (the older `FORGE_APP_ID` still works when it is unset), and `FORGE_ROUTE_SCOPES` limits an app to certain routes with `403` "route not allowed for this app" on any other. Agreed by Sahil and Anurag.
- 2026-12-11: Tier 1 rule kinds `required_call`, `raw_sql` and `schema_break` are defined, with their fields, matching and finding shape, and `compile_tier1` emits exactly these. Agreed by Sahil and Anurag.
- 2026-12-11: `POST /contract` request shapes are fixed: `adr_pages[]` entries are `{page_id, title, version, url}` and `owner_map` is `{page_id: {account_id, display_name, team}}`; `owners[]` entries add `adr_page_id`. Agreed by Sahil and Anurag.
- 2026-12-11: added `GET /contract/{issue_key}/latest`, `GET /runs` and `GET /compliance/summary` for the Rovo actions, MCP tools and the Control Tower page. Migration `004` adds an index on `verification_runs (status, source, created_at DESC)` for them; they also work without it. Agreed by Sahil and Anurag.
- 2026-12-16: `POST /verify-diff` returns `422` for a malformed diff instead of skipping the lines it could not place. Agreed by Sahil and Anurag.
- 2026-12-16: `FAIL_OPEN` also covers Forge `PROXY_ERR` responses with a `5xx` status and no answer within 10 seconds, and the effect on earlier verdicts is stated. Agreed by Sahil and Anurag.
