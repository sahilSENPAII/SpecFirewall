# SpecFirewall collaboration log

Read this file on `main` before starting work. It tracks claims, handoffs, and evidence for Anurag and Sahil. Planned ownership lives in [the task split](shared/task_split.md), API shapes in [the API contracts](shared/api_contracts.md), and live integration evidence in [the spike tracker](shared/spike_results.md). Agent rules live in [AGENTS.md](AGENTS.md).

## Working together

1. Check `main` and the other person's claims before starting. Add your claim under **In progress** with phase and expected files, then publish it on `main` so the other person can see it.
2. Work on your own branch in VS Code. Merge your branch straight into `main`. Publish updates to this file and `AGENTS.md` directly on `main` as docs-only commits.
3. After each meaningful change or handoff, update the current state, claims and next steps. Put the newest log entry first. Keep both entries if concurrent edits overlap.
4. At the team sync, review what merged, which shared files or contracts need changes, and what is blocking the next phase.

## Current state

| Phase | Status |
| --- | --- |
| Skeleton | On `main` in `8eac32f` and `f6c036a`. The repo has the FastAPI health handler, Forge placeholders, draft contracts, and demo templates. |
| Phase 0 · Access checks | Teamwork Graph returned a row, and a smoke query is saved under SpecFirewall; execution by query key from Forge is pending. Jira `PAY-2` is assigned to `rovo-spike`. Demo data is seeded. Sahil disabled the Bitbucket IP allowlist on `one-atlas-zhii` (2026-12-07). Required Bitbucket merge-check behavior passed on the disposable `merge-spike-sandbox` PR after the unset-result fail case blocked it. Testing on `demo-repo` remains pending. `forge environments create` passed (2026-12-07): `sahil-dev` and `anurag-dev` exist for the SpecFirewall app. The `rovo:mcp` spike passed (2026-12-07): Claude Code called a Forge action as an MCP tool on `PAY-2` after the admin tools toggle, OAuth and one-time user consent. The Forge Remote spike passed (2026-12-07): the keepalive on `sahil-dev` reaches `https://specfirewall.onrender.com` through `invokeRemote`, so all of Sahil's Phase 0 spikes are done. |
| Phase 1 · Foundation | Backend `/health` passed locally and in GitHub Actions on `main`. The audit migrations, waiver chain, and provider client are also on `main`. Neon migrations `001` and `002` are applied to the main database and a separate test branch, and `003` to the test branch; `003` is idempotent on `main` in `8e75f83`. All 39 backend tests pass against the test branch, including concurrency. `GET /verdict/{commit_sha}` and `POST /waiver` are on `main` in `1dfa7f1`. Returning `503` when the database is unreachable is on `main` in `585a299`, and a 5 second connect timeout is on `main` in `5ccd068`. API contracts v1 are frozen on `main` in `e5a19df`. The Forge app's first module, a `fiveMinute` `scheduledTrigger` that calls `GET /health` through the Forge Remote `specfirewall-backend`, is on `main` in `7f7cd96`; it is deployed to `sahil-dev`, installed on `one-atlas-zhii` and running, with `status=200` every 5 minutes at 213–378 ms warm latency. Live Groq and Gemini calls are verified with `openai/gpt-oss-120b` and `gemini-3.5-flash-lite`, including fallback. Demo ADRs are on `main` in `d51bffe`. The backend is live on Render Free at `https://specfirewall.onrender.com`. Forge reaches the backend through the remote. Forge Invocation Token verification on every route except `/health` is on `main` in `91eae60`, combined with Anurag's draft and an installation allowlist in `790c9d2`, and live on Render. Verified on 2026-12-08: a signed `invokeRemote` call from `sahil-dev` reaches the handler, an unsigned call gets `401`, and the allowlist accepts only the installation ARI form. Shared `DATABASE_URL` is set on Render. The Gate 1 database path passed on 2026-12-08 (02:41 IST): signed `invokeRemote` calls from `sahil-dev` read `preflight_contracts` and `compiled_adrs` and wrote `verification_runs` and `waiver_audit_log` on shared Neon. Gate 1 still needs validated Groq JSON from Render, which comes with `POST /compile-adr`. |
| Phase 3 · AST engine and judge | `POST /verify-diff` and the orchestrator are on `main` in `81c96bb`, running on placeholder Tier 1 and Tier 2 checks; since `790c9d2` its database calls run in the threadpool. `POST /waiver` now sets a run to `OVERRIDDEN` once every blocking ADR page is waived. |
| Phases 2, 4–6 | Planned. See the task split for owners, dependencies, and gates. |

## In progress

| Owner | Phase | Claim and files |
| --- | --- | --- |
| Anurag | 0 | Teamwork Graph query saved and Jira assignment verified. Required fail/pass behavior was verified on the disposable Bitbucket sandbox. `demo-repo` validation and Forge execution by query key remain pending. |
| Anurag | 1, 5 | Forge lint passed and the `anurag-dev` Bitbucket install is allowed on Render. The local manifest key correction still needs publication. Bitbucket IP allowlisting blocks disposable PR validation from the current network. |
| Sahil | 1 | The keepalive (`7f7cd96`) and the FIT check (`790c9d2`) are on `main`, and the FIT check is verified on Render from `sahil-dev`. The Gate 1 database path is verified from `sahil-dev`. The temporary probes in `forge-app/src/backend/keepalive.js` were never committed, are reverted, and `sahil-dev` is redeployed without them. |

## Next up

| Owner | Phase | Next work |
| --- | --- | --- |
| Anurag | 0 | Run the saved Teamwork Graph query from the deployed Forge app. |
| Anurag | 1, 5 | Coordinate approved sandbox access with Sahil and verify the push, block, and waiver flow on a disposable PR before enabling enforcement on `demo-repo`. The issue panel still needs `POST /waiver` wiring. |
| Sahil | 1 | Close Gate 1 with validated Groq JSON from Render, which comes with `POST /compile-adr`. |
| Sahil | 2–3 | Replace the `calls_schema.check` placeholder with the real required-call, raw SQL and schema checks. Build `POST /compile-adr` writing `compiled_rules_json` as `{"rules": [...]}`, and the contract builder with the `governing_rules_json` snapshot. Work through Gate 1 with Anurag. |
| Both | 1 | Gate 1 requires a Forge trigger to reach the deployed backend, reads and writes for all four tables, and validated JSON from Groq. The first two passed on 2026-12-08; validated Groq JSON from Render remains. |

## Log

### 2026-12-09 IST · Anurag · Phase 5 Bitbucket installation allowlist

Added the `anurag-dev` Bitbucket installation ARI to Render alongside the existing `sahil-dev` ARI and verified both after redeploying `30c77a5`. Public `/health` returned `200` and unsigned `/verdict/fit-check` returned `401`. Bitbucket denied access to `merge-spike-sandbox` due to the workspace IP allowlist. The signed Bitbucket flow still needs validation from an approved network or with help from the workspace admin. Sahil continues `/compile-adr` and the Gate 1 Groq check.

### 2026-12-09 IST · Anurag · Phase 5 Bitbucket development install

Shortened the audit function key in the local `forge-app/manifest.yml` to meet Forge's limit. Manifest validation and `forge lint --environment anurag-dev` passed with Node 24. Deployed the corrected local build and confirmed an up-to-date Bitbucket installation on `one-atlas-zhii` in `anurag-dev`. The new installation still needs authorization in Render before testing the signed push and merge flow. Sahil continues `/compile-adr` and the Groq check.

### 2026-12-09 IST · Anurag · Phase 5 Bitbucket verification flow

Implemented and integrated `4b29f04`. Push verification submits the exact PR commit pair's diff to `/verify-diff` and binds the resulting run to the PR in Forge KVS. The merge check reads the cached verdict, confirms its PR context, and supports an audited emergency allow only when the backend is unavailable. The manifest adds the Bitbucket modules, KVS scope, and operator audit schedule. Node syntax, mocked push and merge checks, stale context handling, waiver status, emergency audit and `git diff --check` passed. Forge lint and the live Bitbucket install and sandbox checks remain pending. Anurag owns those checks. Sahil continues `/compile-adr` and Gate 1 Groq JSON. The backend's real rule checks still need to be ready before enabling Required enforcement on `demo-repo`.

### 2026-12-09 IST · Anurag · Phase 5 Bitbucket cached verdict lookup

Implemented the local `on-merge` handler in `forge-app/src/bitbucket/merge_check.js` and registered the module and PR read scope in `forge-app/manifest.yml`. The handler reads the PR source commit from Bitbucket and requests the cached verdict through Forge Remote. Node syntax, mocked verdict and error paths, and `git diff --check` passed. The code is local. Anurag still owns push-time verification, audited `FAIL_OPEN`, and validation on a disposable PR after the Bitbucket installation is allowed by Render. Sahil continues the compiler and Gate 1 Groq check. Keep Required enforcement disabled on the demo repo until the real checks and push-to-verdict path are verified.

### 2026-12-08 IST · Sahil · Phase 1 Gate 1 database path

The Gate 1 database path passed on Render with shared Neon at 02:41 IST, through signed `invokeRemote` calls from `sahil-dev` made by a temporary probe in `forge-app/src/backend/keepalive.js`. `GET /verdict` before the run returned `404` "no verdict for commit". `POST /verify-diff` returned `200` with run `d7a12ef0-b567-4263-90da-d222ba81aa53`, `PASS`, `tier2_status` `SKIPPED` and `latency_ms` 166. `GET /verdict` after returned `200` with the same `run_id`. `POST /waiver` returned `200` with waiver `338d3171-5efd-47d1-adff-8bf26d426ec5` at the chain genesis (`prev_hash` all zeros). This covers reads of `preflight_contracts` and `compiled_adrs` and writes to `verification_runs` and `waiver_audit_log`. Earlier `500`s were caused by quotes around `DATABASE_URL` on Render, which Anurag fixed. The probe was never committed, has been reverted, and `sahil-dev` is redeployed without it. Two probe runs remain in shared Neon (`commit_sha` `gate1-probe-*`), and the genesis waiver is a probe waiver (reason "Gate 1 probe, not a real waiver"); it stays because the chain is append-only. Recorded in `shared/spike_results.md`. Remaining for Gate 1: validated Groq JSON from Render, which comes with `POST /compile-adr`. For Anurag: the deployed backend now reads and writes shared Neon, so the merge check and issue panel can call `GET /verdict` and `POST /waiver` through `invokeRemote` against real data.

### 2026-12-08 IST · Anurag · Phase 1 FIT branch reconciliation

Recorded the superseded FIT draft `71f2ec2` in merge `b815124` and verified that the merge retained the exact tree of `cac2ac7`. Fast-forwarded `Anurag` to the combined history. The combined FIT implementation in `790c9d2` is the version to build on.

### 2026-12-08 IST · Anurag and Sahil · Phase 1 Render database configuration

Sahil confirmed the signed `sahil-dev` probe passed with only the installation ARI allowed and reached the verdict handler at 02:10 IST. Anurag added shared `DATABASE_URL` in Render and reported the redeploy live. After the redeploy, public `GET /health` returned `200` and unsigned `GET /verdict/fit-check` returned `401`. Gate 1 remains pending: make a signed Forge request, verify reads and writes across all four Neon tables, and validate Groq JSON from the deployed backend.

### 2026-12-08 IST · Sahil · Phase 1 FIT verified on Render

Verified the Forge Invocation Token check from `790c9d2` on Render with a temporary probe in `forge-app/src/backend/keepalive.js`, deployed to `sahil-dev` only. Each run also called `GET /verdict/fit-check` through `invokeRemote` and logged the status and body. The signed call reached the handler and got `503` "DATABASE_URL is not set", so the token, app ID and installation were accepted. An unsigned call got `401`. After the bare UUID was removed from `FORGE_INSTALLATION_IDS`, the signed call still passed, so the allowlist works with the ARI form `ari:cloud:ecosystem::installation/<uuid>` only (run at 02:10 IST). Recorded as PASS in `shared/spike_results.md`. The probe was never committed and is reverted in the working tree; `sahil-dev` keeps running it until the next deploy. Remaining: redeploy `sahil-dev` from `main`, set shared `DATABASE_URL` on Render, then Gate 1. For Anurag: `FORGE_INSTALLATION_IDS` needs the ARI form for each environment's install (`sahil-dev`, `anurag-dev`, `development`, `production`); a bare UUID from `forge install list` does not match. Next is shared `DATABASE_URL` on Render, then Gate 1.

### 2026-12-08 IST · Anurag and Sahil · Phase 1 installation ARI check

Sahil reported that the signed `sahil-dev` verdict probe reached the handler and returned `503` because `DATABASE_URL` was unset. Anurag removed the bare UUID from the Render allowlist and redeployed `e808bbd`; `/health` returned `200` and the unsigned verdict probe returned `401`. Sahil will repeat the signed probe with the ARI-only allowlist before Anurag connects shared Neon.

### 2026-12-08 IST · Anurag · Phase 1 Render FIT deployment

Configured `FORGE_APP_ID` and `FORGE_INSTALLATION_IDS` for the `sahil-dev` Jira installation and deployed Render from `main` at `a176c10`, which includes `790c9d2`. Public `GET /health` returned `200`, and unsigned `GET /verdict/fit-check` returned `401`. The signed `sahil-dev` call is pending. Keep shared `DATABASE_URL` unset until that call reaches the verdict handler.

### 2026-12-08 IST · Sahil · Phase 1 combined Forge token check

Merged Anurag's FIT draft (`71f2ec2` on `Anurag`) into our check in `790c9d2` on `sahil`. There is now one implementation, `verify_forge_invocation_token` in `backend/app/core/forge_auth.py`, applied to the API router; `/health` stays open. From Anurag's draft it adds the `FORGE_INSTALLATION_IDS` setting (comma-separated, in `.env.example`), so a token whose `app.installationId` is not listed gets `401`. It returns `503` `forge authentication is not configured` when `FORGE_APP_ID` or `FORGE_INSTALLATION_IDS` is empty. It checks the header (`alg` `RS256`, string `kid`), requires the `iss`, `aud`, `exp` and `app` claims, and requires `app` to be an object. The JWKS fetch has a 3 second timeout, and `503` `forge signing keys unavailable` is returned when the keys cannot be fetched. It also adds `leeway=10` seconds for clock difference between Forge and Render. Every other failure still returns `401` `invalid forge invocation token`. The installation ID in the token is an ARI (`ari:cloud:ecosystem::installation/<uuid>`, per the Forge Remote essentials), so each `FORGE_INSTALLATION_IDS` entry needs that prefix if `forge install list` shows a bare UUID. In the same commit, `/verify-diff` runs its database calls through `run_in_threadpool`, so a slow Neon connection no longer blocks the event loop, and `judge.evaluate` is still awaited directly. `shared/api_contracts.md` now has the two `503` cases in Authentication and a merge-check `401` row ("backend rejected the Forge token (configuration error)", `FAIL_OPEN` does not apply). It also notes that `GET /verdict` `violations[]` includes needs-review items marked `citation_valid: false`, and has a 2026-12-08 Changes entry. Then rebased `sahil` on `origin/main`, keeping both sides of the `CONTEXT.md` conflicts. Verified: all 39 backend tests pass against the Neon test branch before and after the rebase. The new cases are an installation that is not allowed, a missing or non-object `app`, a wrong `alg` and a missing `kid` (all `401`), an empty app ID or allowlist and a JWKS connection error (`503`), and a token that expired 5 seconds ago passing within the leeway. Remaining: set `FORGE_INSTALLATION_IDS` on Render (installation IDs for `sahil-dev`, `anurag-dev`, `development` and `production` from `forge install list`), redeploy from `main`, and check that an unsigned request gets `401` and a signed `invokeRemote` request reaches a handler. Then set `DATABASE_URL` and run Gate 1. For Anurag: your draft `71f2ec2` is merged in, so `anurag` should not merge its own `backend/app/core/forge_auth.py`, nor that commit's changes to `main.py`, `config.py` and `test_routes.py`. The router dependency in `backend/app/api/routes.py` is the only place the check is applied.

### 2026-12-08 IST · Sahil · Phase 3 verify-diff orchestrator and waiver override

Implemented `POST /verify-diff` in `81c96bb` on `sahil`, as an `async` route on the existing router, so it keeps the Forge token check. `backend/app/ast_engine/orchestrator.py` loads the latest `preflight_contracts` row for the issue and uses its `governing_rules_json`, setting `contract_id` on the run. Without a contract it falls back to the rules in every `compiled_adrs` row, read from `compiled_rules_json["rules"]`, and leaves `contract_id` null. Tier 1 calls `diff_imports.check(diff, rules)` and a new `calls_schema.check(diff, rules)` placeholder with the tier 1 rules. Tier 2 awaits `judge.evaluate(hunks, rules)` with the tier 2 rules only. With no tier 2 rules `tier2_status` is `SKIPPED`, `LLMUnavailable` gives `TIER2_UNAVAILABLE` and Tier 1 still decides, and otherwise it is `OK`. Any `BLOCK` violation makes the run `BLOCKED`; otherwise any needs-review item makes it `NEEDS_REVIEW`; otherwise it is `PASS`. `WARN` findings are returned but never block. Each request writes one `verification_runs` row. `POST /waiver` now returns the run's `status`, and in the same transaction as the append sets a `BLOCKED` or `NEEDS_REVIEW` run to `OVERRIDDEN` once waivers exist for every ADR page with a `BLOCK` or needs-review finding in the run. This is in `shared/api_contracts.md` with a 2026-12-08 Changes entry. Verified: all 30 backend tests pass against the Neon test branch. They cover `PASS`, `BLOCKED`, `WARN`-only `PASS`, `NEEDS_REVIEW`, an outage with a Tier 1 block (`BLOCKED`, `TIER2_UNAVAILABLE`), an outage alone (`PASS`), the latest contract chosen over an older one, the `compiled_adrs` fallback with a null `contract_id`, the run row and `GET /verdict`, a partial waiver that keeps `BLOCKED`, and the full waiver flipping to `OVERRIDDEN`. Remaining: real Tier 1 and Tier 2 checks replacing the stubs, including `calls_schema`. Until then every run is `PASS`. For Anurag: the orchestrator calls `diff_imports.check(unified_diff, tier1_rules)` and `await judge.evaluate(hunks, tier2_rules)`. Both rule lists are governing rule dicts (`rule_id`, `adr_page_id`, `adr_version`, `tier`, `severity`, `rule`, `quote`), already filtered by `tier`. Each finding must have `adr_page_id` and `severity` (`BLOCK` or `WARN`, from the rule). It should also have `rule_id`, `file`, `line` and `message`, plus `quote` from the judge. The judge marks an invalid citation with `"citation_valid": false`; the orchestrator puts those in `needs_review[]` and everything else in `violations[]`. `violations_json` stores the violations followed by the needs-review items, so `GET /verdict` `violations[]` includes needs-review items, marked by `citation_valid: false`. `diff_imports` has no hunk parser yet, so the orchestrator passes the whole diff as one hunk, `[{"diff": unified_diff}]`; expose a parser from `diff_imports` and the orchestrator will switch to it. The fallback expects `compiled_rules_json` as `{"rules": [...]}` in governing rule shape, which matters for the Tier 1 compiler output.

### 2026-12-08 IST · Anurag · Phase 1 shared Neon migration

Confirmed the shared Neon endpoint differed from the test endpoint and verified the `001` and `002` prerequisites. Applied `003_adr_contracts.sql` in one transaction and checked both new tables, the latest-contract index, and the nullable foreign key before commit. Shared Neon had zero existing verification runs, so the existing-row compatibility result comes from the earlier test branch check. Sahil and Anurag should verify Forge authentication on a protected route before adding shared `DATABASE_URL` to Render and running Gate 1.

### 2026-12-07 IST · Sahil · Phase 1 Forge Invocation Token verification

Every backend route except `GET /health` now requires a Forge Invocation Token (FIT), in `91eae60` on `sahil`. A FastAPI dependency on the router in `backend/app/api/routes.py` reads `Authorization: Bearer <token>`, as Forge Remote sends it from `invokeRemote`, and checks it the way the [Forge Remote essentials](https://developer.atlassian.com/platform/forge/remote/essentials/) describe. It verifies the RS256 signature against `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json`, the issuer `forge/invocation-token`, `aud` and `app.id` against the new `FORGE_APP_ID` setting (default `ari:cloud:ecosystem::app/c905dd88-58e5-4d6c-8199-88f86ca0ad84`, also in `.env.example`), and the expiry. Any failure returns `401` with `{"detail": "invalid forge invocation token"}`. PyJWT's `PyJWKClient` caches the key set for 5 minutes and refetches on an unknown key ID. There is no switch to turn verification off. The new dependency is `pyjwt[crypto]`. Added an Authentication section and a dated Changes entry to `shared/api_contracts.md`. Separately, `8e75f83` adds `IF NOT EXISTS` to migration `003`, like `001` and `002`, because the DB tests re-apply every migration and failed with `relation "compiled_adrs" already exists` on the test branch. Verified: the 6 published JWKS keys are all RSA with `alg: RS256`, and all 22 backend tests pass against the Neon test branch. The tests sign tokens with a test RSA key and cover a valid token, a missing header, a wrong audience, issuer or `app.id`, an expired token, a bad signature, a malformed token and an open `/health`. Remaining: merge into `main`, redeploy Render from `main`, then set `DATABASE_URL` in Render, then Gate 1. For Anurag: every backend call must go through `invokeRemote("specfirewall-backend", ...)`; direct `curl` to anything but `/health` now returns `401`. Migration `003` changed only by `IF NOT EXISTS`, so re-applying it to the test branch or shared Neon is safe.

### 2026-12-07 IST · Anurag · Phase 1 Forge backend authentication draft

Prepared Forge Invocation Token validation locally on `anurag` in `backend/app/core/forge_auth.py` and wired it to the API router. `/health` stays public for the keepalive. Backend configuration needs `FORGE_APP_ID` and the approved `FORGE_INSTALLATION_IDS`. Local backend checks passed (11 passed, 2 database checks skipped), including rejection of missing, expired, wrong-audience and wrong-installation tokens. Sahil and Anurag should review the caller configuration and waiver authorization, then verify a real signed Forge request before connecting shared Neon to Render. The code remains local for that review.

### 2026-12-07 IST · Sahil · Phases 0–1 Forge Remote keepalive

Added the first real Forge module in `7f7cd96` on `sahil`. `forge-app/manifest.yml` now declares the remote `specfirewall-backend` (`https://specfirewall.onrender.com`, `operations: [compute]`, which `invokeRemote` requires) and a `fiveMinute` `scheduledTrigger`, `backend-keepalive`, that runs the `keepalive` function in `forge-app/src/backend/keepalive.js`. The function calls `GET /health` with `invokeRemote` from `@forge/api` and logs one line per run with the HTTP status and latency in ms. A trigger pointing straight at the remote through an `endpoint` module would skip app code, so there would be no Forge log line, and it would not make a plain `GET /health`. The runtime is now `nodejs24.x`, the app ID is unchanged, and `package-lock.json` is committed. The backend needs no change; it does not check the Forge Invocation Token yet. Verified: `forge lint` reports no issues. Deployed to `sahil-dev` and installed in Jira on `one-atlas-zhii`; `forge logs -e sahil-dev` shows three runs about 5 minutes apart (23:21–23:31 IST), all `backend keepalive status=200`, with warm latency 213–378 ms. This closes the Forge Remote spike, recorded as PASS in `shared/spike_results.md`, and all of Sahil's Phase 0 spikes are done. Adding the remote made this deploy a major version. Next: Sahil wires the orchestrator against Anurag's stubs and builds the contract builder with the `governing_rules_json` snapshot, and both work on Gate 1. For Anurag: call the backend from the merge check with `invokeRemote("specfirewall-backend", { path: ... })`; the remote is already declared with `compute`.

### 2026-12-07 IST · Anurag · Phase 1 Neon test migration

Confirmed the `001` and `002` prerequisites and applied `003_adr_contracts.sql` on the Neon test branch. All 13 existing runs retained a null `contract_id`. Smoke checks confirmed ADR and contract inserts, valid and null run links, and rejection of a nonexistent contract ID. Rolled back all smoke rows. Shared Neon migration and Forge Remote verification remain pending.

### 2026-12-07 IST · Anurag · Phase 1 ADR and contract migration

Implemented `003_adr_contracts.sql` in `dcfd2e0` with integer Confluence versions, a build-time governing rule snapshot, the owner map and latest-contract index, and a nullable verification-run foreign key. Updated `models_adr.py` and the migration notes. The staged diff passed `git diff --cached --check`. PostgreSQL validation and application to Neon are pending. Anurag validates the migration. Sahil can wire the agreed snapshot shape into the contract builder and continue the Forge Remote spike.

### 2026-12-07 IST · Sahil · Phase 1 API contracts v1

Froze `shared/api_contracts.md` as v1, agreed with Anurag, in `e5a19df` on `sahil`. Further changes need both owners and a dated entry under **Changes** at the end of the file; `POST /a2a/rpc` stays unfrozen until Phase 4. Added the base URL `https://specfirewall.onrender.com` (Render Free), the merge check rules, the `FAIL_OPEN` break-glass and the Tier 2 outage policy. `tier2_status` uses the database values `OK`, `TIER2_UNAVAILABLE` and `SKIPPED`. Documentation only; no code or tests changed. For Anurag: the Required merge check calls `GET /verdict/{commit_sha}`, allows `PASS` and `OVERRIDDEN`, blocks `BLOCKED` (with ADR citations) and `NEEDS_REVIEW`, blocks a `404` as verification pending, and blocks a `503`, other `5xx`, a timeout or an unreachable backend as backend unavailable. `FAIL_OPEN=true` (a Forge variable, changed by redeploy) allows only the backend-unavailable case, and every merge it allows, plus each switch on or off with time and person, goes to Forge storage (KVS) and Forge logs. A Forge `scheduledTrigger` (`fiveMinute`) calls `GET /health` to keep the backend awake. If both models fail, Tier 1 still runs and blocks on its own violations, and a run is never `BLOCKED` only because Tier 2 is down.

### 2026-12-07 IST · Anurag · Phase 1 orchestrator stubs and schema draft

Added `diff_imports.check(diff, rules)` and async `judge.evaluate(hunks, rules)` in `c5007a8`. Both return empty placeholder findings for Sahil’s orchestrator development and must be replaced before enforcement. Drafted migration `003` for `compiled_adrs` and `preflight_contracts` in `backend/migrations/README.md`. `git diff --cached --check` passed. The Python smoke check could not run through the local launcher. Anurag and Sahil should review the schema before adding SQL. Sahil can use the stubs to wire the orchestrator while the Forge Remote spike remains pending.

### 2026-12-07 IST · Anurag · Phase 1 Render backend deployment

Deployed `backend/Dockerfile` from GitHub `main` at `989ec53` to a Render Free web service. Render marked the deploy live and the public [health endpoint](https://specfirewall.onrender.com/health) returned `{"status":"ok"}`. Sahil can use `https://specfirewall.onrender.com` for the Forge Remote spike. Database and provider credentials were not configured. Gate 1 and the scheduled health check remain pending.

### 2026-12-07 IST · Anurag · Phase 0 Bitbucket spike integration

Integrated `spikes/merge-check/` into `main` in `0699a73`. The sandbox fail and pass cases are complete. Next, Anurag and Sahil will agree on the merge check response to a `/verdict` `503` before wiring up the real check and validating it on `demo-repo`.

### 2026-12-07 IST · Anurag + Codex · Phase 0 Bitbucket Required merge-check spike

On the disposable `one-atlas-zhii/merge-spike-sandbox`, the Required `SpecFirewall merge spike` check blocked PR #1 while `SPIKE_RESULT` was unset. After Sahil set it to `pass` and redeployed the development app, retrying the same PR merged it; Bitbucket showed `1 of 1 check passed` and `SpecFirewall spike passed.` The real implementation and validation on `demo-repo` remain pending.

### 2026-12-07 IST · Sahil · Phases 0–1 connect timeout, direct merges and Forge environments

Added `connect_timeout=5` to the per-request database connection in `backend/app/api/routes.py`, so an unresponsive database returns the existing `503` within about 5 seconds, and changed `AGENTS.md` to describe direct merges into `main` (rebase on `origin/main`, then fast-forward) instead of PRs, in `5ccd068` on `sahil`. Verified: all 12 backend tests pass against the Neon test branch, and a request against a non-responding address returned `503` after 5.0 seconds. Recorded the `forge environments create` check as PASS in `shared/spike_results.md`: `sahil-dev` and `anurag-dev` exist for the SpecFirewall app alongside `development`, `staging` and `production`. Remaining: the Forge Remote spike. For Anurag: deploy with `forge deploy -e anurag-dev`; the shared `development` environment is deployed only from `main` at gates. Merge your branch straight into `main` after rebasing on `origin/main`.

### 2026-12-07 IST · Sahil · Phase 0 rovo:mcp spike

Recorded the `rovo:mcp` spike as PASS in `shared/spike_results.md` in `1d45e48`. A throwaway app, `specfirewall-mcp-spike`, was deployed to the development environment and installed in Jira on `one-atlas-zhii`; its `rovo:mcp` module exposes Forge actions as tools. Claude Code called `fetch-comments` on `PAY-2` and got a valid response. An external client needs three steps first: a site admin turns on "Expose tools to MCP-compatible apps" under Connected apps (off by default), the client adds `https://mcp.atlassian.com/forge/<app uuid>` and completes OAuth, and each user gives a one-time Forge consent on the first tool call. The consent screen lists every scope in the manifest, so the real app should request only what its tools need, and it should define `app.rovo` metadata, which becomes required on 2027-01-05. Remaining: the Forge Remote spike and the `forge environments create` check. The Judge Setup Guide needs the admin toggle and the consent step. For Anurag: MCP tools 1-2 (`get_governing_adrs`, `get_preflight_contract`) should be Forge actions referenced by the single `rovo:mcp` module in the real app, alongside tools 3-4.

### 2026-12-07 IST · Sahil · Phase 1 database unavailable handling

`GET /verdict/{commit_sha}` and `POST /waiver` now return `503` with `{"detail": "database unavailable"}` when the database cannot be reached at connect time (bad host, DNS failure, Neon down), instead of `500`, in `585a299` on `sahil`. Only connection errors are mapped; errors inside the handlers are unchanged. Updated `shared/api_contracts.md` and added a test that points `DATABASE_URL` at an unreachable host. All 12 backend tests pass against the Neon test branch. Remaining: merge `sahil` into `main` and deploy the backend. For Anurag: a `503` from these endpoints now means the backend has no database configured or cannot reach it, never a verdict.

### 2026-12-07 IST · Sahil · Phase 1 verdict and waiver endpoints

Replaced the `501` placeholders for `GET /verdict/{commit_sha}` and `POST /waiver` in `backend/app/api/routes.py` with real handlers in `1dfa7f1`. `GET /verdict` returns the latest verification run for the commit as `run_id`, `status` and `violations`. `POST /waiver` checks the run exists, appends to the waiver chain, re-verifies the chain and returns `waiver_id`, `prev_hash`, `entry_hash` and `chain_valid`. Both return `404` for an unknown commit or run and `503` when `DATABASE_URL` is not set. Documented in `shared/api_contracts.md`. Added `backend/tests/test_routes.py`. All 11 backend tests pass against the Neon test branch. Remaining: merge into `main` and deploy the backend. For Anurag: the endpoints are real on `sahil` and reach `main` with the next merge. The merge check can call `GET /verdict` and the issue panel waiver button can call `POST /waiver` instead of using fixed stubs; treat `404` as no verdict or unknown run and `503` as backend not configured.

### 2026-12-07 IST · Sahil · Phases 0–1 access, data and providers

Registered the Forge app (app ID on `main` in `9191819`) and added Anurag as an Admin contributor and as site admin on `one-atlas-zhii`. Disabled the Bitbucket IP allowlist via the admin email. Seeded demo data: Confluence space `PAYARCH` with ADR-001 to ADR-005 labelled `adr`; Jira project `PAY` with epic `PAY-1` and stories `PAY-2`, `PAY-3`, `PAY-4` linked to the ADRs (`PAY-2` replaces `PAY-42`); Bitbucket project `Payments` with `demo-repo` on `main`. Applied migrations `001` and `002` to the Neon main database and a test branch, and the backend tests pass against the test branch. Updated the LLM models in `cc96400` and added each provider's error to `LLMUnavailable`. Updated spike results in `83066cb`. For Anurag: the next migration number is `003`, and local Neon access on Jio networks needs the `/etc/resolver/neon.tech` DNS workaround.

### 2026-12-07 IST · Anurag + Codex · Phase 0 Jira assignment

Assigned the seeded demo issue `PAY-2` to `rovo-spike` and confirmed the assignee persisted after reload. A deployment of SpecFirewall's own connector is still pending.

### 2026-12-06 IST · Anurag + Codex · Phase 1 backend health

Verified `GET /health` locally and in GitHub Actions on `main`. The backend health workflow is merged in `8ecbd40`. Backend deployment and Forge remote configuration are next.

### 2026-12-06 IST · Anurag + Codex · Phase 0 access update

Sahil registered SpecFirewall and added Anurag as a Forge contributor. Saved the Teamwork Graph smoke query. Forge execution by query key is pending. Bitbucket workspace access is blocked by its IP allowlist.

### 2026-12-06 IST · Anurag + Codex · Phase 0 Jira agent spike

Confirmed `rovo-spike` can be selected in a Jira draft on the demo site. `PAY-42` did not show up in the search, so assignment on a saved SpecFirewall issue is pending. Next check: Bitbucket merge check.

### 2026-12-06 IST · Anurag + Codex · Phase 0 Teamwork Graph spike

Selected `one-atlas-zhii` in Query Builder and verified that a Jira work item query returned one row. The Save query dialog listed no Forge apps for the account, so no query key was issued. Updated `shared/spike_results.md`. Sahil owns Forge app registration and contributor setup. Anurag resumes the persisted query check once the app appears.

### 2026-12-06 IST · Anurag + Codex · Collaboration setup

Added `AGENTS.md` and `CONTEXT.md`. Reviewed the three commits below against the tracked files and task split. Existing runtime tests and live services were not run for this handoff. See **Next up** for each owner's next steps.

### Sahil · Phase 1 follow-up · `daffc92`

Added `backend/migrations/002_waiver_seq.sql` and changed the waiver chain to read in database sequence order. Updated the audit model and waiver tests. Migrations `001` and `002` are required before exercising the current chain against a fresh database.

### Sahil · Team coordination · `eb424c5`

Added `shared/task_split.md` with team ownership, dependencies, phase gates, and the demo site and deployment plan.

### Sahil · Phases 0–1 · `03124dd`

Added `verification_runs` and `waiver_audit_log` with a commit SHA lookup index, a hash chain guarded by a Postgres advisory transaction lock, and a Groq client with Gemini fallback, JSON Schema validation, and outage signaling. Added tests for provider behavior and chain integrity, example model configuration, and a Rovo spike result. Live database and provider verification remain to be recorded.

## Log entry format

Use a dated heading in IST with owner and phase. Write what changed, where it lives, the commit or PR if available, what was verified, what remains, and any effect on the other teammate. Keep environment variable names, migration order, and integration blockers visible. Keep secret values out of the log.
