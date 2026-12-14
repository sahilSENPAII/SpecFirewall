# SpecFirewall architecture

[Judge walkthrough](JUDGE_SETUP.md) · [QA Pass A](shared/release_qa.md) · [API contracts](shared/api_contracts.md)

## System diagram

```mermaid
flowchart TB
    C["Confluence · ADR events"] --> S
    J["Jira panel · Contract Agent"] --> S
    I["MCP · Rovo · Simulator"] --> S
    B["Bitbucket PR"] <-->|Push and merge checks| W["Forge workspace app"]
    S["Forge site app"] <-->|Links and owners| G["Teamwork Graph"]
    S --> A
    W --> A
    W <-->|PR binding and audit| K[("Forge KVS")]
    A["Forge Remote"] --> R["Render · FastAPI<br/>Verify token and route access"]
    R --> P["Compile ADRs"]
    R --> V["Verify diff"]
    R --> D["Build contract<br/>Jira panel and A2A agent"]
    R --> H["Verdict cache by commit SHA<br/>Hash-chained waivers and reports"]
    V --> T["Tier 1 · deterministic checks"]
    T --> U["Tier 2 · semantic checks when applicable<br/>Validate quotes and added lines"]
    U --> F["Decide verdict<br/>On TIER2_UNAVAILABLE, Tier 1 still enforces"]
    P <--> M["Groq with Gemini fallback"]
    U <--> M
    P --> L
    F --> L
    D <--> L
    H <--> L
    L["Backend database operations"] <--> N[("Neon PostgreSQL")]
    classDef forge fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef store fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class S,W forge
    class K,N store
```

## From page to contract

The [site app](forge-site-app/manifest.yml) handles Jira and Confluence scopes separately from the [Bitbucket workspace app](forge-app/manifest.yml). Both use Node 24. The demo uses one Bitbucket installation in sahil-dev. Both checks need its installation-specific KVS records.

1. The [Confluence trigger](forge-site-app/src/confluence/adr_trigger.js) reads current pages labelled `adr` after creation, updates or label addition. It converts the document to text and sends the integer version and owner to `POST /compile-adr`.
2. The [compiler route](backend/app/api/routes.py) guards against older versions and reuses unchanged body hashes. A new body produces explicit Tier 1 rules and semantic Tier 2 rules. Compilation validates quotes with whitespace collapsed. If both providers fail, the route returns 503 without writing a partial compilation.
3. The panel and MCP link lookup use [persisted graph queries](shared/teamwork_graph.md) with Jira REST link fallback. They check current Confluence visibility and labels. The panel resolves owners through Query 2. The assigned agent uses user-scoped REST links and enriches current page identities with graph or matching saved metadata.
4. The [contract builder](backend/app/a2a/contract_builder.py) snapshots compiled rules and versions, owners and a Markdown checklist. Uncompiled pages appear separately. The displayed ADR sections and blocking checklist group identical trimmed quotes per page. The stored snapshot keeps every rule for enforcement. A2A uses `/a2a/json-rpc` and returns a final agent message over SSE for streaming requests.

**Freshness matters.** A page edit does not rewrite a saved contract. Check the compiled version, regenerate the contract, then verify the patch again. Existing verification runs keep their contract reference.

## One verification pipeline

IDE, PR and simulator calls use `POST /verify-diff` with sources `mcp_ide`, `bitbucket_pr` and `judge_sim`. The [orchestrator](backend/app/ast_engine/orchestrator.py) loads the newest issue snapshot. Without one, it uses all compiled ADRs. An existing incomplete snapshot can therefore yield narrower coverage than expected.

- **Tier 1** checks imports, dependency declarations, path restrictions, required call order, dynamic SQL and selected SQL migration changes. Partial functions and SQL assembled in intermediate variables can escape these checks.
- **Tier 2** evaluates changed hunks. The [judge](backend/app/llm/judge.py) requires a known rule ID, exact stored quote and matching added file line. Severity and ADR identity come from the snapshot. Invalid citations enter review. Unknown rule IDs have no page to waive and require a rerun.
- **Provider outage** yields `TIER2_UNAVAILABLE` and leaves Tier 1 in control. With no semantic rules the status is `SKIPPED`. A confirmed BLOCK takes precedence over review items. WARN alone permits a pass.

## Enforcement and exceptions

The [push handler](forge-app/src/bitbucket/merge_check.js) resolves full commits, requires exactly one Jira key in the title or source branch and verifies the PR diff. It binds the run to the repository, PR, issue and both commits in KVS before refreshing the comment.

| On-merge result | Action |
|---|---|
| PASS or OVERRIDDEN with matching binding | Allow |
| BLOCKED or NEEDS_REVIEW | Refuse until fixed or resolved |
| Missing verdict or stale binding | Refuse pending fresh push verification |
| Invalid token or malformed response | Refuse and investigate |
| Backend unavailable | Refuse by default. Only configured outage exceptions with a successful [audit](forge-app/src/bitbucket/break_glass.js) can allow |

MCP waiver requests post Jira comments. The [panel resolver](forge-site-app/src/issue_panel/resolver.js) checks issue access, a recent Bitbucket run, the current SHA verdict, the selected finding and live Confluence ownership or Jira ADMINISTER permission. The backend trusts the signed app to supply the authenticated approver.

The [waiver log](backend/app/db/waiver_chain.py) uses a PostgreSQL transaction lock and SHA-256 links in sequence order. Approval changes the run to OVERRIDDEN once all blocking and review pages are covered. Control Tower rechecks the chain. A corrected SHA needs its own run.

## Operations and data boundaries

- Render hosts FastAPI. The workspace app calls public `/health` every five minutes. Health checks process availability only. [Product routes](backend/app/core/forge_auth.py) validate signed Forge tokens, app and installation allowlists and configured route scopes.
- Neon stores compiled rules, contract snapshots, verification findings and waiver decisions. Forge KVS also stores PR comment IDs. Groq and Gemini may receive ADR text, rules and patch excerpts. Keep credentials outside Git and use synthetic fixtures.
- Control Tower and Rovo summarize recorded runs. Historical blocks can remain after a subsequent fix. Verify the current SHA before drawing conclusions. Stored latency excludes connection setup, the run insert and client transport.
