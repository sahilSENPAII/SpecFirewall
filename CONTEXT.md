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
| Phase 0 · Access checks | Teamwork Graph runs queries. Saving one still needs Forge app access. Jira lets Anurag select `rovo-spike` as an assignee in a draft. A saved assignment on a SpecFirewall test issue is pending. |
| Phase 1 · Foundation | The audit migrations, waiver chain and provider client are on `main`. Applying the migrations to Neon, a live provider call, and the Forge-to-backend gate still need evidence. |
| Phases 2–6 | Planned. See the task split for owners, dependencies, and gates. |

## In progress

| Owner | Phase | Claim and files |
| --- | --- | --- |
| Anurag | 0 | Teamwork Graph spike. Query execution verified in the demo site. Persisting and executing by query key pending Forge app contributor access. Evidence in `shared/spike_results.md`. |
| Sahil | — | No active claim recorded. |

## Next up

| Owner | Phase | Next work |
| --- | --- | --- |
| Anurag | 0 | Check whether Bitbucket exposes a custom merge check. Finish the Jira assignment when a SpecFirewall test issue is available and save the Teamwork Graph query once app access is in place. |
| Anurag | 1 | Start with the `compiled_adrs` and `preflight_contracts` schema and migration. Coordinate the next migration number with Sahil. Then prepare the backend deployment and CI path within the no-spend rule. Add Forge remote config after the registered app ID and backend URL are available. |
| Sahil | 0–1 | Confirm the status of demo seeding and Forge app registration and share the app ID and contributor setup when ready. Check the MCP and Forge Remote spikes, coordinate Neon migrations, and record a live waiver-chain concurrency check. |
| Both | 1 | Freeze the API contracts together. Gate 1 requires a Forge trigger to reach the deployed backend, reads and writes for all four tables, and validated JSON from Groq. |

## Log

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
