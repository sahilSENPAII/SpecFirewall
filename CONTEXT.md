# SpecFirewall collaboration log

Read this file on `main` before starting work. It tracks claims, handoffs, and evidence for Anurag and Sahil. Planned ownership lives in [the task split](shared/task_split.md), API shapes in [the API contracts](shared/api_contracts.md), and live integration evidence in [the spike tracker](shared/spike_results.md). Agent rules live in [AGENTS.md](AGENTS.md).

## Working together

1. Check `main` and the other person's claims before starting. Add your claim under **In progress** with phase and expected files, then publish it on `main` so the other person can see it.
2. Work on your own branch in VS Code. Bring code into `main` through a PR. Publish updates to this file and `AGENTS.md` directly on `main` as docs-only commits.
3. After each meaningful change or handoff, update the current state, claims and next steps. Put the newest log entry first. Keep both entries if concurrent edits overlap.
4. At the team sync, review what merged, which shared files or contracts need changes, and what is blocking the next phase.

## Current state

| Phase | Status |
| --- | --- |
| Skeleton | On `main` in `8eac32f` and `f6c036a`. The repo has the FastAPI health handler, Forge placeholders, draft contracts, and demo templates. |
| Phase 0 · Access checks | Teamwork Graph returned a row, and a smoke query is now saved under SpecFirewall. Execution by query key from Forge is pending. Jira saved `PAY-2` with `rovo-spike` as assignee. Sahil reports Bitbucket workspace access is restored. The demo repo merge check is pending. |
| Phase 1 · Foundation | Backend `/health` passed locally and in GitHub Actions on `main`. The audit migrations, waiver chain, and provider client are also on `main`. Backend deployment, live database and provider checks, and Forge-to-backend integration are pending. |
| Phases 2–6 | Planned. See the task split for owners, dependencies, and gates. |

## In progress

| Owner | Phase | Claim and files |
| --- | --- | --- |
| Anurag | 0 | Teamwork Graph query saved and Jira assignment verified. Forge execution by query key and the Bitbucket merge check are pending. |
| Sahil | — | No active claim recorded. |

## Next up

| Owner | Phase | Next work |
| --- | --- | --- |
| Anurag | 0 | Run the Bitbucket merge-check spike once the demo repo link is available. Run the saved Teamwork Graph query from the deployed Forge app. |
| Anurag | 1 | Prepare the backend deployment within the no-spend rule, then configure the Forge remote. Coordinate the next migration number with Sahil before adding `compiled_adrs` and `preflight_contracts`. |
| Sahil | 0–1 | Forge app registered and Anurag added as a contributor. Confirm demo seeding, check MCP and Forge Remote, coordinate Neon migrations, and verify waiver-chain concurrency. |
| Both | 1 | Freeze the API contracts together. Gate 1 requires a Forge trigger to reach the deployed backend, reads and writes for all four tables, and validated JSON from Groq. |

## Log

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
