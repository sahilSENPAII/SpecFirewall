# SpecFirewall instructions for coding agents

These rules apply to Codex and other coding agents. Read [CONTEXT.md](CONTEXT.md) for the live handoff, [the task split](shared/task_split.md) for ownership, and [the API contracts](shared/api_contracts.md) before changing an interface.

## Before starting

- Check the current branch, working tree, and latest `origin/main`. Preserve user changes and coordinate before reconciling divergent branches.
- Read the handoff on `main` and check who owns and has claimed the task. Record a claim before changing overlapping files. Ask the owner before taking over their work.
- Anurag works on local `anurag` (GitHub currently spells it `Anurag`), and Sahil works on `sahil`. Integrate from `main` before starting new work.

## Branches and handoffs

- Commit feature code on the owner's branch and merge it straight into `main`: rebase on `origin/main`, then fast-forward. Keep changes to shared files such as `forge-app/manifest.yml`, `backend/app/main.py`, migrations, and `shared/` small and coordinated, and pull `main` often. Agree on migration numbers before adding migrations.
- Keep `AGENTS.md` and `CONTEXT.md` on `main`. Commit and push updates to these two files directly to `main` as separate docs-only changes. Use a separate checkout when necessary to preserve the user's active VS Code branch.
- Update `CONTEXT.md` after a meaningful change or handoff. Include phase, owner, status, affected files, checks, blockers, and next steps for both teammates. Include the code commit when available. Preserve both sets of log entries if edits overlap.
- Stage by explicit path and review the staged diff. Use small commits and the configured Git identity. Get authorization before publishing code, merging into `main`, deploying, changing remotes, or changing shared environments. Use a regular push and reconcile any non-fast-forward result.

## Project rules

- Match the existing Python and JavaScript style. Keep secrets in ignored local environment files or the appropriate secret store. Put only variable names and safe example values in `.env.example` and note new requirements in the handoff. Use free infrastructure within the agreed no-spend limit.
- Follow the shared API contracts. Coordinate changes to routes, schemas, verdicts, and database interfaces with both teammates. Mark draft or stub behavior clearly.
- Run deterministic checks first. Accept semantic findings only with a verbatim ADR quote and valid changed diff lines. Send invalid citations to `NEEDS_REVIEW`. Report model outages as `TIER2_UNAVAILABLE` and keep Tier 1 active. A model outage alone cannot block a merge.
- Cache verdicts by commit SHA and serialize appends to the waiver chain. Check impacted behavior as appropriate and record the commands and outcomes you actually observed. Keep live deployment and database claims tied to evidence.