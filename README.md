# SpecFirewall

SpecFirewall turns architecture decisions into executable guardrails. Coding agents can check proposed changes over MCP before they are pushed, while Bitbucket can enforce the same rules before merge. Findings are designed to include a verbatim ADR citation and the relevant diff lines.

Start with the [judge walkthrough](JUDGE_SETUP.md) to try the PAY-2 demo. Use the [release QA checklist](shared/release_qa.md) for the live Jira and Bitbucket flow. The [collaboration log](CONTEXT.md) tracks deployed versions and work in progress.

## Repository map

| Path | Purpose |
| --- | --- |
| `forge-app/` | Bitbucket workspace app for push verification, Required verdict checks and keepalive |
| `forge-site-app/` | Jira issue panel, Control Tower, Confluence ADR events, Rovo and MCP actions |
| `backend/` | FastAPI service, verification engine, PostgreSQL migrations and tests |
| `shared/` | Cross-team API contract and risk-spike tracker |
| `demo-repo/` | Synthetic checkout/payments fixture for end-to-end demos |

## How verification flows

1. Confluence events send ADR updates to the backend. The compiler saves rules and source quotes by page version.
2. The Jira panel resolves linked ADRs and generates a preflight contract. The contract preserves the rules used at generation time.
3. The Bitbucket push check sends the diff to the backend. The Required merge check reads the verdict for that commit SHA.
4. An authorized approver can waive a blocking ADR from the Jira panel. The backend records the approval in the hash-chained audit log.

## Local setup

Use Python 3.12, Node.js 24 and the Forge CLI for Forge work. Run the following PowerShell commands from the repository root.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -e ".\backend[dev]"
uvicorn app.main:app --reload --app-dir backend
```

Check [local health](http://127.0.0.1:8000/health). This checks the process only. The backend reads environment variables from the process. Set them before startup for integration work. Keep credentials out of Git. Product routes require signed Forge calls. See the [API contracts](shared/api_contracts.md).

Both manifests contain registered app IDs. Contributors should use their own Forge development environment. Run `npm ci` in each app directory before working on it.

### Tests

Use a fresh test database for `DATABASE_URL`. Some tests clear audit and verification tables. Never point the suite at shared or production data. With the variable unset, database tests are skipped.

```powershell
python -m pytest -q backend/tests
Push-Location forge-site-app
npm test
Pop-Location
Push-Location forge-app
npm test
Pop-Location
```

## Engineering rules

- Run deterministic checks before any LLM-based judgment.
- Accept semantic findings only when their quote is verbatim in the stored ADR and their line range exists in the diff.
- Surface unverifiable findings as `NEEDS_REVIEW`; do not silently treat them as passes.
- Keep Tier 1 checks available during LLM outages. An LLM outage alone must not block a merge.
- Cache verification verdicts by commit SHA so merge checks read the result computed for that commit.
- Serialize waiver-log writes while extending the hash chain.

See [shared/spike_results.md](shared/spike_results.md) for the Day 1 access checks and [demo-repo/README.md](demo-repo/README.md) for the synthetic fixture boundary.

