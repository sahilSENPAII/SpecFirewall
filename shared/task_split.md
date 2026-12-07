# SpecFirewall — Task Split (Anurag & Sahil)

Build window: Dec 6 – Dec 20, 2026. Code freeze: Dec 18. Deadline: Dec 22, 12:00 PM PT (Dec 23, 1:30 AM IST).

---

## 1. Ground rules settled at the Dec 6 sync

| Topic | Decision |
|---|---|
| Main site | `one-atlas-zhii.atlassian.net` (Sahil's Forge demo site, expires early March 2027). `specfirewall-dev` is backup only. |
| Repo owner | Sahil (`sahilSENPAII/SpecFirewall`). Anurag is a collaborator. |
| Forge app owner | Sahil registers the SpecFirewall Forge app in his developer space and pastes the real app ID into `manifest.yml`. Anurag is added as a contributor in the Developer Console. |
| Installs on the demo site | Sahil is org admin; Anurag is site admin on `one-atlas-zhii` (granted Dec 6), so either can run `forge install`. The demo org has no billing. |
| Deploy collisions | Each person deploys to a personal Forge environment (`anurag-dev`, `sahil-dev`). The shared `development` environment is only deployed from `main` at gates. Verify `forge environments create` on CLI v16 before relying on it. |
| Manifest edits | `manifest.yml` changes go in small PRs to `main`, pulled every morning. Never keep manifest changes on a long-lived branch. |
| Cross-dependencies | Each person writes a stub with the frozen signature for anything the other depends on, so nobody waits. Stubs live in the real module file and are replaced by the owner. |
| Cost | Nothing billable: no Forge LLMs, no Forge Containers, no paid plans, no card added anywhere. |
| Commits | Local commit by author, push via PR, no Claude attribution lines. |

---

## 2. Ownership by area

| Area | Anurag | Sahil |
|---|---|---|
| Infra | Monorepo skeleton (done), FastAPI skeleton, Dockerfile, Render Free + CI, Forge `remotes` config | Repo owner, demo site setup, demo data seeding, Forge app registration + app ID, contributor/admin access |
| Database | `compiled_adrs`, `preflight_contracts` | `verification_runs`, `waiver_audit_log`, waiver hash chain with chain-head locking |
| Teamwork Graph | Query 1: issue → epic/goal → linked ADR pages | Query 2: ADR page → author/owning team, TWG client (naming, scopes, backoff) |
| LLM | Tier 1 compiler, quote validator, LLM judge (NEEDS_REVIEW logic) | LLM client (Groq → Gemini fallback, LLMUnavailable), Tier 2 compiler, `/compile-adr` endpoint |
| AST engine | Diff parser, imports, banned packages, forbidden paths (Python + TS) | Required calls/guards, raw SQL, schema diffs, orchestrator (`/verify-diff`), verdict cache (`/verdict/{commit_sha}`) |
| Agents | `rovo:agentConnector`, A2A 1.0 SSE server | Contract builder, `rovo:agent` + 2 actions |
| MCP | Tools 1–2: `get_governing_adrs`, `get_preflight_contract` | Tools 3–4: `preflight_check_patch`, `request_adr_waiver`, live IDE test |
| Bitbucket | Merge check (`on-code-pushed` computes, `on-merge` reads cache) | PR comment trigger with citation table |
| UI | Jira issue panel + waiver button | Jira global page Control Tower + Judge Simulator |
| Tests | Tier 1 + judge tests | Orchestrator, outage path, waiver chain, concurrency, cache tests |
| Shipping | QA pass A, Marketplace listing, README + Judge Setup Guide | QA pass B, benchmark, demo video, Devpost |

---

## 3. Dependency map and stubs

| Consumer | Needs from | Stub owner writes by |
|---|---|---|
| Sahil: orchestrator | Anurag: `diff_imports.check(diff, rules)` and `judge.evaluate(hunks, rules)` | Anurag, Dec 7 (signatures returning empty results) |
| Anurag: merge check | Sahil: `GET /verdict/{commit_sha}` | Sahil, Dec 7 (route returning a fixed PASS) |
| Anurag: judge | Sahil: `llm/client.py` | Done in Sahil's Phase 1 commit |
| Sahil: contract builder | Anurag: TWG Query 1 output shape | Anurag, Dec 8 (sample JSON in `shared/api_contracts.md`) |
| Anurag: issue panel waiver button | Sahil: `POST /waiver` | Sahil, Dec 7 (route returning fixed hashes) |
| Everyone: integration tests | Sahil: demo data on the demo site | Sahil, Dec 6–7 (blocking, done first) |
| Gate 1 | Anurag: Render Free URL; Sahil: real Forge app ID | Dec 7 |

---

## 4. Phases

### Phase 0 — Spikes (Dec 6)

| Anurag | Sahil |
|---|---|
| TWG Query Builder returns rows for a test persisted query | Rovo on demo site (done: passes on one-atlas-zhii) |
| `rovo:agentConnector` deploys and agent is assignable | `rovo:mcp` deploys and appears under Connected apps |
| `bitbucket:mergeCheck` appears in a demo-site repo's settings | Forge Remote reaches a hello-world backend |
| | `forge environments create` works on CLI v16 (app owner) |

Anurag installs his own spike apps on the demo site (he is site admin there). Record results in `shared/spike_results.md`. A failed spike switches that piece to its fallback listed there.

### Phase 1 — Foundation (Dec 6 – Dec 7)

**Sahil (priority order)**
1. Seed demo data on the demo site (blocks everyone):
   - Confluence space with 5 ADR pages labelled `adr` (texts from `demo-repo/adrs/`)
   - Jira space `PAY`: 1 epic, 3 tickets including `PAY-2`, linked to the ADR pages
   - Bitbucket repo `demo-repo` with the checkout (Python) and payments (TS) service
2. Neon project; apply `001_audit_tables.sql`; run the DB concurrency test
3. Audit tables, waiver hash chain, LLM client (Claude Code prompt, Phase 1 commit)
4. Stubs: `GET /verdict/{commit_sha}`, `POST /waiver`
5. Register the real Forge app (`forge register` in `forge-app/`), paste the app ID into `manifest.yml`, add Anurag as contributor
6. Freeze `shared/api_contracts.md` with Anurag

**Anurag**
1. Set `remotes` in `manifest.yml` to the Render Free URL once the app ID is in
2. FastAPI on Render Free with CI and `/health`
3. `compiled_adrs`, `preflight_contracts` tables
4. Stubs: `diff_imports.check`, `judge.evaluate`

**Gate 1 (Dec 7 night):** Forge trigger → Render Free → reads/writes all 4 tables → returns validated JSON from Groq.

### Phase 2 — TWG and ADR compiler (Dec 8 – Dec 9)

| Anurag | Sahil |
|---|---|
| TWG Query 1 + scopes; sample output JSON in contracts | TWG Query 2 + `twg/client.js` (naming, backoff, empty-result detection) |
| Confluence page trigger for `adr` pages → `/compile-adr` | `compiler_tier2.py` (semantic rules, BLOCK/WARN, exact quote) |
| `compiler_tier1.py` + verbatim quote validator | `POST /compile-adr`: hash, cache skip, merge tiers, validate, upsert |

**Gate 2 (Dec 9 night):** saving an ADR updates Neon within 3 s; TWG returns ADRs and owners for `PAY-2`.

### Phase 3 — AST engine and judge (Dec 10 – Dec 12)

| Anurag | Sahil |
|---|---|
| `diff_imports.py`: diff → files + line ranges; imports, manifests, forbidden paths (Python + TS) | `calls_schema.py`: required guards, raw SQL, SQL/OpenAPI schema breaks |
| `judge.py`: Tier 2 on hunks; invalid citations → NEEDS_REVIEW | `orchestrator.py` for `/verify-diff`: Tier 1, Tier 2, outage policy, waivers, write runs; real `/verdict` cache |
| 10 tests (4 violating, 4 clean, 2 fabricated-quote) | 10 tests (multi-ADR, latency, waiver override, outage, concurrent waivers, cache hit/miss) |

**Gate 3 (Dec 12 night):** 20/20 tests pass; every seeded violation caught in under 2 s; invalid citations land in NEEDS_REVIEW.

### Phase 4 — Agents and MCP (Dec 13 – Dec 15)

| Anurag | Sahil |
|---|---|
| `rovo:agentConnector` (`productContexts: [jira]`, `streaming: true`) | `contract_builder.py` (contract markdown + JSON, stored) |
| `a2a/sse_server.py`: A2A 1.0 JSON-RPC + SSE progress + final contract | `rovo:agent` + actions `list_blocked_prs`, `summarize_adr_compliance` |
| MCP tools 1–2 | MCP tools 3–4; enable under Connected apps; live Cursor/Claude Code self-fix test |

If A2A streaming slips past Dec 14, ship the agent without streaming first.

**Gate 4 (Dec 15 night):** assigning `@SpecFirewall` posts the contract; an IDE agent catches a violation via `preflight_check_patch`, fixes it, passes on retry.

**Rebalance check at Gate 4:** whoever is ahead takes the Judge Simulator UI from Phase 5.

### Phase 5 — Bitbucket gate, UI, simulator (Dec 16 – Dec 18, code freeze)

| Anurag | Sahil |
|---|---|
| `merge_check.js`: `on-code-pushed` fetches diff → `/verify-diff`; `on-merge` reads `/verdict` and blocks | `pr_comment_trigger.js`: citation table, NEEDS_REVIEW section, owner mention, waiver link |
| `jira:issuePanel`: contract, linked ADRs, runs timeline, waiver button (owner/admin only) | `jira:globalPage`: metrics, active blocks, chain integrity, One-Click Judge Simulator |

**Gate 5 — code freeze (Dec 18 midnight):** all 4 workflows pass end to end on the deployed app.

### Phase 6 — Ship (Dec 19 – Dec 20)

| Anurag | Sahil |
|---|---|
| QA pass A: ADR edit → Jira assign → Bitbucket block → waiver → unblock | QA pass B: MCP OAuth, Rovo Chat, simulator after cold start |
| Marketplace listing assets (icons, copy, privacy/terms, egress); Sahil submits it, since only the app owner's developer space can list the app | Benchmark: 40–50 labelled cases, precision/recall, false-block rate, NEEDS_REVIEW rate, rejected citations, p50/p95 latency |
| README, architecture overview, 5-step Judge Setup Guide | Demo video (both voice sections, Anurag records his parts by Dec 19) and Devpost draft |

**Final sign-off (Dec 20 night):** cold-start smoke test, video review, bonus proofs, both teammates on the Devpost project.

### Buffer (Dec 21 – Dec 22)

Fixes only. Submit by Dec 22, 11:00 AM PT.

---

## 5. Daily sync (10:00 PM IST, 15 minutes)

1. What merged today
2. Any manifest, schema or contract change needed tomorrow
3. Any blocker, and whether a stub or fallback unblocks it
