# SpecFirewall

**Your architecture decisions, enforced at the merge button.**

Teams write architecture decision records (ADRs) in Confluence, and then nothing checks the code against them. Reviewers forget them, new teammates haven't read them, and AI coding agents have never seen them. SpecFirewall turns ADR pages into rules and checks every code change against them: from a coding agent before a pull request exists, and in Bitbucket before a merge. Every finding cites the file, the line and the exact ADR sentence it breaks.

Built on Atlassian Forge for Codegeist 2026 by Sahil and Anurag.

[Judge walkthrough](JUDGE_SETUP.md) · [Architecture](ARCHITECTURE.md) · [API contracts](shared/api_contracts.md) · [Privacy](PRIVACY.md)

## How it works

| Where | What SpecFirewall does |
|---|---|
| **Confluence** | Compiles a page labelled `adr` into rules when it is created, edited or labelled. Every rule keeps a word-for-word quote from the page, and a rule whose quote isn't in the page is rejected. |
| **Jira** | Builds a preflight contract for an issue: the ADRs linked to it and its parent, their owners from Teamwork Graph, and the rules that apply. The issue panel shows recent runs and lets the ADR owner or a Jira administrator approve a waiver. |
| **Coding agents (MCP)** | Exposes four tools through Atlassian's Forge MCP endpoint. `preflight-check-patch` returns PASS or BLOCKED for a diff, so an agent can fix its code before opening a pull request. The [agent skill](skills/specfirewall-preflight/SKILL.md) sets up this loop. |
| **Bitbucket** | Verifies each push, keeps one comment on the pull request up to date, and blocks the merge through a Required merge check while the verdict is BLOCKED or NEEDS_REVIEW. |
| **Rovo and Control Tower** | A Rovo agent answers "Which pull requests are blocked?" and "How did we do on ADR compliance this week?". The Control Tower page in Jira shows block rates, top violated ADRs, latency and the waiver audit chain, and its Judge Simulator runs any diff against an issue's ADRs. |

### Example

[ADR-002](demo-repo/adrs/ADR-002-payment-idempotency.md) says: *"Every payment handler must call verifyIdempotencyKey before creating, capturing or refunding a payment."*

```ts
async function createPayment(request) {
  return gateway.charge(request);   // BLOCKED: ADR-002, the key is never checked
}
```

```ts
async function createPayment(request) {
  const stored = await verifyIdempotencyKey(request.idempotencyKey);
  if (stored) return stored;
  return gateway.charge(request);   // PASS
}
```

## Two tiers of checks

- **Tier 1 (deterministic)** runs on every change, with no model: required call order, string-built SQL, breaking schema changes, banned packages, forbidden imports and paths. Python is parsed with `ast` and TypeScript with tree-sitter.
- **Tier 2 (semantic)** asks a model to judge the changed lines against the rules Tier 1 can't express. A finding counts only if its quote matches the stored ADR text exactly and it points at a line the diff added. Anything else goes to NEEDS_REVIEW.
- **A model outage never blocks a merge on its own.** The run is marked TIER2_UNAVAILABLE and Tier 1 still decides.

Waivers are appended to a hash-chained log: each entry's SHA-256 covers the one before it, so editing or deleting a waiver breaks the chain, and the chain is re-verified on every read.

## Results

All figures come from the linked records.

- **Live backend:** 27 runs on PAY-2 covered all 18 seeded violations, with Tier 2 healthy on every run. Median check time 1049 ms, maximum 1611 ms. ([CONTEXT.md](CONTEXT.md))
- **Merge gate:** on real pull requests, a violating commit was blocked and refused at merge, then passed and merged once fixed. Tested in development and on the production apps. ([Release QA](shared/release_qa.md), [CONTEXT.md](CONTEXT.md))
- **Offline Tier 1 benchmark:** 37 labelled cases, precision 1.00 with no false positives. Recall 0.73, or 1.00 without the seven known gaps Tier 1 is not designed to catch. ([Benchmark](shared/benchmark_results.md))

**Known limits:** compiling a published ADR takes longer than our 3-second target, mostly because Atlassian can take time to deliver the event. Judges' installations share one database, so use made-up data only. The Contract Agent works only on the hosted demo site. Details are in the [judge walkthrough](JUDGE_SETUP.md).

## Architecture

```mermaid
flowchart LR
    C[Confluence] --> S[Forge site app]
    J[Jira, Rovo, MCP] --> S
    B[Bitbucket] <--> W[Forge Bitbucket app]
    S --> R[Forge Remote]
    W --> R
    R --> A[FastAPI backend]
    A --> T1[Tier 1 checks]
    A --> T2[Tier 2 model judge]
    A --> N[(Neon PostgreSQL)]
```

- **Two Forge apps on Node.js 24.** Bitbucket merge checks need a workspace-scoped app, and the Jira and Confluence modules need a site app.
- **One backend** in Python (FastAPI) on Render, reached only through Forge Remote. It verifies the Forge Invocation Token on every route except `/health`.
- **Neon PostgreSQL** stores compiled ADRs, contracts, verification runs and the waiver log. Verdicts are cached by commit SHA, so the merge check reads a stored result.
- **No paid services:** Render Free, Neon Free and free model tiers (Groq, with Gemini as fallback).

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full diagram and data flow.

## Repository

| Path | Contents |
|---|---|
| [`forge-site-app/`](forge-site-app/manifest.yml) | Confluence trigger, Jira issue panel and Control Tower, Rovo agent, MCP tools, Contract Agent |
| [`forge-app/`](forge-app/manifest.yml) | Bitbucket merge checks, pull request comments, keepalive, emergency override audit |
| [`backend/`](backend/app/main.py) | FastAPI service: ADR compiler, verification pipeline, contracts, waivers |
| [`demo-repo/`](demo-repo/README.md) | Synthetic checkout and payments services with five demo ADRs |
| [`skills/`](skills/specfirewall-preflight/SKILL.md) | Agent skill for the preflight loop |
| [`shared/`](shared/api_contracts.md) | API contracts, benchmark, release QA and team docs |

## Try it

**Install it, or use the hosted demo:** follow [JUDGE_SETUP.md](JUDGE_SETUP.md). It has the installation links, setup for your own site, and a five-step walkthrough of the hosted demo.

**Run the backend locally** with Python 3.11+, Node.js 24 and the Forge CLI:

```bash
cp .env.example .env              # fill in your own values; never commit them
python -m venv backend/.venv
source backend/.venv/bin/activate  # Windows: backend\.venv\Scripts\Activate.ps1
pip install -e "./backend[dev]"
uvicorn app.main:app --reload --app-dir backend
```

`/health` at http://127.0.0.1:8000/health checks only that the process is up. Every other route needs a signed call from a Forge app. To work on the Forge apps, run `npm ci` in each app folder and deploy to your own Forge development environment.

**Run the tests:**

```bash
python -m pytest -q backend/tests
(cd forge-site-app && npm test)
(cd forge-app && npm test)
```

Database tests use `DATABASE_URL` and clear tables, so point it at an empty test database, never shared data. They are skipped when it isn't set.

## Contributing

See [AGENTS.md](AGENTS.md) for branch and handoff rules, [CONTEXT.md](CONTEXT.md) for the current state, and the [API contracts](shared/api_contracts.md) before changing an interface.
