# SpecFirewall

SpecFirewall checks proposed code changes against architecture decision records (ADRs) in Confluence. A developer can check a patch from an IDE, a reviewer can inspect citations in Bitbucket, and an ADR owner can approve a documented exception in Jira.

**Try the [five-step judge walkthrough](JUDGE_SETUP.md)** · [Architecture and diagram](ARCHITECTURE.md) · [Release QA Pass A](shared/release_qa.md)

## A payment change from issue to merge

1. A Confluence event compiles [ADR-002](demo-repo/adrs/ADR-002-payment-idempotency.md). It requires an idempotency check before charging a customer.
2. Jira issue PAY-2 inherits decisions from epic PAY-1. The SpecFirewall panel or Contract Agent saves the applicable rules, versions and owners.
3. An IDE agent sends a diff through MCP. If a new payment handler skips the check, the finding identifies the file, line, rule and ADR quote. The agent can fix the patch and check again. The [agent skill](https://github.com/sahilSENPAII/SpecFirewall/blob/main/skills/specfirewall-preflight/SKILL.md) sets up this loop in Claude Code and other agents.
4. Bitbucket independently verifies the pushed commit and updates a PR comment. The Required check reads the stored verdict when someone attempts to merge.
5. The team can review runs and waiver chain integrity in Jira Control Tower, try a patch in Judge Simulator or ask Rovo for a compliance summary.

## Demo scope

The synthetic [checkout and payments fixture](demo-repo/README.md) covers event publishing and ledger isolation, payment idempotency, parameterized SQL, approved dependencies and synchronous service calls. Use synthetic data only. ADR text and patch excerpts can reach external model providers.

The [offline benchmark](shared/benchmark_results.md) covers 37 Tier 1 cases, including seven known gaps. It does not measure hosted semantic verification. The hosted verification timings and the waiver and merge checks on `demo-repo-qa` are recorded in the [release QA](shared/release_qa.md).

## Repository map

| Path | Purpose |
|---|---|
| [Site app](forge-site-app/manifest.yml) | Jira, Confluence, Teamwork Graph, Rovo, A2A and MCP |
| [Workspace app](forge-app/manifest.yml) | Bitbucket checks, PR comments, keepalive and emergency audit |
| [Backend](backend/app/main.py) | FastAPI, rule compilation, verification and persistence |
| [Migrations](backend/migrations/README.md) | PostgreSQL schema and setup |
| [Shared contracts](shared/api_contracts.md) | Routes, payloads and enforcement policy |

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

The GitHub Actions workflow checks HTTP health only. For ownership and integration rules see [AGENTS.md](AGENTS.md) and the [task split](shared/task_split.md).
