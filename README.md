# SpecFirewall

SpecFirewall turns architecture decisions into executable guardrails. Coding agents can check proposed changes over MCP before they are pushed, while Bitbucket can enforce the same rules before merge. Findings are designed to include a verbatim ADR citation and the relevant diff lines.

This repository is the project skeleton. The verification engine, Forge modules, integrations, persistence, and evaluation fixtures are being built in phases; API payloads are an initial draft until the team freezes them.

## Repository map

| Path | Purpose |
| --- | --- |
| `forge-app/` | Atlassian Forge manifest and module entry-point stubs |
| `backend/` | FastAPI service and verification-engine package layout |
| `shared/` | Cross-team API contract and risk-spike tracker |
| `demo-repo/` | Synthetic checkout/payments fixture for end-to-end demos |

## Local setup

Requirements: Python 3.11 or newer, Node.js 20 or newer, and (for Forge work) the Forge CLI.

```powershell
Copy-Item .env.example .env
python -m venv backend/.venv
.
backend\.venv\Scripts\Activate.ps1
python -m pip install -e .\backend
uvicorn app.main:app --reload --app-dir backend
```

The backend exposes `GET /health`. Product API routes are present as explicit `501 Not Implemented` stubs until their owners implement them. See [shared/api_contracts.md](shared/api_contracts.md) for the draft payload shapes.

For the Forge app, replace the placeholder app ID in `forge-app/manifest.yml` with the ID created by `forge create`, then configure the required Forge scopes and modules as each integration is implemented. The manifest is intentionally not deployable yet.

## Engineering rules

- Run deterministic checks before any LLM-based judgment.
- Accept semantic findings only when their quote is verbatim in the stored ADR and their line range exists in the diff.
- Surface unverifiable findings as `NEEDS_REVIEW`; do not silently treat them as passes.
- Keep Tier 1 checks available during LLM outages. An LLM outage alone must not block a merge.
- Cache verification verdicts by commit SHA so merge checks read the result computed for that commit.
- Serialize waiver-log writes while extending the hash chain.

See [shared/spike_results.md](shared/spike_results.md) for the Day 1 access checks and [demo-repo/README.md](demo-repo/README.md) for the synthetic fixture boundary.

