# SpecFirewall: Devpost draft

Codegeist 2026, Software Teams category. Owner: Sahil. Phase 6 draft.

## Notes for editors (delete before submitting)

- Sources: `CONTEXT.md` on `origin/main` at `923e291` and `shared/spike_results.md`. Every claim below is recorded there as built and verified, unless it is marked **[PENDING]**.
- **[PENDING]** marks a part that is built but not yet checked live, or not yet built. Before submitting, either verify it and remove the tag or cut the sentence.
- **[TBD: ...]** marks a number we have not measured yet. Benchmark numbers come from `shared/benchmark_results.md`, which another agent is producing.
- Pending at the time of writing: Teamwork Graph queries from the deployed app (Query 1 runs on a Jira and Confluence REST fallback), the Bitbucket merge check on `demo-repo` (verified on a sandbox repo), the live issue panel waiver, the live A2A contract agent, live MCP tools 1 and 2, the Bitbucket PR comment, and confirmation that Render runs the Tier 2 judge from `8ef66f7`.

---

## Inspiration

Most teams write their architecture decisions down. An architecture decision record (ADR) in Confluence says, for example, that every payment handler must check an idempotency key, or that the checkout service must never write to the ledger. Then the code drifts away from it. Reviewers do not remember every ADR, new teammates have not read them, and AI coding agents have never seen them at all. The decision only matters if someone notices the violation in review.

We wanted the ADR itself to be the check. If the team has already decided something in Confluence, a pull request that breaks it should be stopped before merge, with the exact sentence it breaks, and the coding agent writing the change should be able to ask the same question before it opens the pull request.

## What it does

SpecFirewall turns ADR pages in Confluence into rules and checks code changes against them in four places.

1. **ADRs become rules.** When a page labelled `adr` is created, edited or labelled in Confluence, SpecFirewall compiles it into machine-checkable rules. Each rule carries a verbatim quote from the ADR. A rule whose quote is not found word for word in the page is rejected.
2. **Preflight from the coding agent.** SpecFirewall exposes its tools over MCP through Atlassian's Forge MCP endpoint. A coding agent such as Claude Code calls `preflight-check-patch` with a Jira issue key and a diff, and gets back `PASS` or `BLOCKED` with each violation as `file:line`, the rule and the ADR quote. The agent fixes the code and calls the tool again before it opens a pull request. A second tool, `request-adr-waiver`, asks the ADR owner for a waiver by commenting on the Jira issue and mentioning the owner; it never approves anything itself.
3. **A merge gate in Bitbucket.** A Forge merge check computes a verdict when code is pushed to a pull request, and a Required merge check reads the cached verdict for the source commit and blocks the merge on `BLOCKED` or `NEEDS_REVIEW`. **[PENDING: verified on a sandbox repository; the run on `demo-repo` is still to be done.]**
4. **Rovo and Jira.** A Rovo agent answers questions such as "Which pull requests are blocked right now?" and "How did we do on ADR compliance this week?". The SpecFirewall Control Tower, a Jira global page, shows block rate, `NEEDS_REVIEW` and `TIER2_UNAVAILABLE` rates, latency percentiles, top violated ADRs and rules, blocked pull requests and recent runs, and confirms that the waiver audit chain is intact. Its Judge Simulator tab runs any diff against an issue's ADRs and shows the verdict with citations.

Waivers are approved only by the ADR owner (or a Jira administrator) in the SpecFirewall Jira issue panel, and each approved waiver is appended to a hash-chained audit log. **[PENDING: the issue panel is built and unit tested; the live approval is still to be checked.]**

A Rovo agent connector, the SpecFirewall Contract Agent, builds a preflight contract for a Jira issue: the ADRs that govern it, every rule with its quote, and a checklist of blocking rules. **[PENDING: built and tested with mocks; the live Jira assignment is still to be checked.]**

## How we built it

**Two Forge apps.** Bitbucket merge checks need a workspace-scoped app, and the Jira and Confluence modules need a site app, so SpecFirewall is two Forge apps on the Node.js 24 runtime.

- The Bitbucket app has two `bitbucket:mergeCheck` modules: `on-code-pushed` fetches the pull request diff and sends it to the backend for a verdict, and `on-merge` reads the cached verdict for the source commit. It also has a five-minute `scheduledTrigger` that keeps the free backend awake, and an hourly audit of the break-glass setting.
- The site app has a Confluence `trigger` for page and label events, a `jira:globalPage` (the Control Tower, UI Kit), a `jira:issuePanel` (UI Kit), a `rovo:agent` with two actions, a `rovo:mcp` module exposing four actions as tools, and a `rovo:agentConnector` that speaks A2A 1.0 JSON-RPC through a Forge `endpoint`.

Both apps reach the backend through a Forge Remote with `invokeRemote`. The backend verifies the Forge Invocation Token on every route except `/health`, accepts only allowlisted app and installation IDs, and limits each app to the routes it needs.

**Backend.** A FastAPI service in Python on Render's free tier. It compiles ADRs (`POST /compile-adr`), verifies diffs (`POST /verify-diff`), serves the cached verdict for a commit (`GET /verdict/{commit_sha}`), builds preflight contracts (`POST /contract`), records waivers (`POST /waiver`) and serves the run history and compliance summary for the Control Tower and the Rovo agent.

**Database.** Neon Postgres on the free plan holds compiled ADRs, preflight contracts, verification runs and the waiver audit log. Verdicts are cached by commit SHA, so the merge check reads a stored result instead of recomputing it.

**Tier 1: deterministic checks.** Tier 1 rules are compiled from explicit ADR clauses without a model and checked on the added lines of the diff. Python is parsed with the standard `ast` module and TypeScript with tree-sitter. Rule kinds cover required calls (for example, `createPayment` must call `verifyIdempotencyKey` before the gateway call), SQL built from strings, breaking schema changes, banned packages, imports and forbidden paths. Tier 1 always runs.

**Tier 2: the model as judge, with quote validation.** Semantic ADR clauses, such as "no synchronous payments calls from checkout", are compiled into Tier 2 rules and judged by a model on the changed hunks. We use free model APIs: Groq first, with Gemini as fallback. A Tier 2 finding counts only when its quote matches the stored ADR text exactly and it points at lines the diff actually added. Anything else goes to `NEEDS_REVIEW` instead of blocking. If both models are down, the run is marked `TIER2_UNAVAILABLE` and the verdict comes from Tier 1 alone: a model outage never blocks a merge by itself.

**Teamwork Graph.** The plan is to use Teamwork Graph to go from a Jira issue to its epic and linked ADR pages, and from an ADR page to its owner. A test query returned rows in the Query Builder and a smoke query is saved under the app. **[PENDING: running the saved queries from the deployed app. Today the issue-to-ADR lookup uses Jira remote links and the Confluence `adr` label through the user-scoped REST APIs, and owner lookup through Teamwork Graph is in progress.]**

**Hash-chained waiver log.** Each waiver records the run, the ADR page, the approver, the reason and the time. Its hash is SHA-256 over the previous entry's hash plus a canonical JSON encoding of the entry, starting from an all-zero genesis hash. Appends take a Postgres advisory transaction lock, so two concurrent waivers cannot fork the chain. Every waiver response, the compliance summary and the Control Tower re-verify the whole chain. A run becomes `OVERRIDDEN` once every ADR page it violates has a waiver.

**Break glass.** If the backend is unreachable, the merge check blocks with "SpecFirewall backend unavailable, retry shortly". An administrator can set `FAIL_OPEN` for that case only; every merge allowed this way, and every change to the setting, is written to Forge storage and logs, which still work when the backend is down.

## Challenges we ran into

- **Two apps, not one.** Bitbucket merge checks need a workspace-scoped installation, which does not fit with Jira and Confluence modules in the same app. We split SpecFirewall into a Bitbucket app and a site app and gave the backend per-app route scopes.
- **Forge tokens and installations.** The backend's installation allowlist accepts only the installation ARI form, and each environment's installation has to be listed. Every new installation meant another allowlist update before signed calls worked.
- **Bitbucket details.** The demo workspace came with IP allowlisting that blocked access until we turned it off, and the Bitbucket API returned 12-character commit hashes that the merge check had to resolve to full hashes.
- **MCP setup.** Before an external client can call Forge MCP tools, a site admin has to enable tool exposure for the installation, the client has to complete OAuth, and each user has to consent to the app's scopes. Adding Jira scopes also made the next site app deploy a major version, which needs an upgrade on every installation.
- **Teamwork Graph access.** The Teamwork Graph API is in Forge Preview and raw Cypher is closed to new apps, so queries have to be registered as persisted queries in TWG Labs by an app contributor and run by query key. A missing scope returns an empty result rather than an error, which made failures hard to tell apart from no data.
- **Local DNS.** Our ISP's resolver could not resolve Neon or the domain Forge serves UI Kit frames from, so pages stayed on the loading skeleton. A per-domain macOS resolver file fixed both.
- **No spend.** We set a hard rule of no paid services: Render Free, Neon Free, free model tiers and no Forge LLMs or Containers. Render Free sleeps when idle, so a Forge scheduled trigger calls `/health` every five minutes.
- **Trusting the model.** Model findings can cite rules that do not exist or quote text that is not in the ADR. We validate every quote verbatim and every cited line against the diff, and send anything that fails to `NEEDS_REVIEW`.

## Accomplishments that we're proud of

- An ADR edited in Confluence is compiled into rules on the live backend. ADR-002 compiled into 1 Tier 1 and 2 Tier 2 rules with no rejected quotes in about 4 seconds on Render. ADR-003 compiled from a label event into 2 Tier 1 and 4 Tier 2 rules.
- The self-fix loop works end to end from Claude Code: on `PAY-2`, a `createPayment` without `verifyIdempotencyKey` came back `BLOCKED` with rule `3112961-T1-R1` and the exact ADR-002 quote, and the fixed patch came back `PASS`.
- The Rovo agent answered blocked-PR and compliance questions in Rovo chat with numbers that matched the database.
- A Required Bitbucket merge check blocked a pull request without a verdict, then allowed the merge after the push check computed one. **[PENDING: on `demo-repo`; verified on a sandbox repository.]**
- The Control Tower and all three Judge Simulator examples passed live checks: ADR-002 and ADR-003 violations `BLOCKED` with exact quotes, and the compliant change `PASS`.
- Model outages degrade to Tier 1 instead of blocking, and the waiver chain stays valid under concurrent appends; both are covered by backend tests.
- Benchmark on [TBD: number] labelled cases: precision [TBD], recall [TBD], false-block rate [TBD], `NEEDS_REVIEW` rate [TBD], rejected citations [TBD], p50 latency [TBD] ms and p95 latency [TBD] ms. See `shared/benchmark_results.md`.

## What we learned

- Forge covers much more than UI: merge checks, Rovo agents, MCP tools, A2A agents and scheduled triggers are all manifest modules, and one remote backend can serve all of them.
- A model is useful for the semantic parts of an ADR, but only with a deterministic check on what it says. Verbatim quote validation turned the model from something we had to trust into something we could check.
- A merge gate has to decide what happens when it fails. Writing down the outage policy, the `NEEDS_REVIEW` path and the break-glass audit before building the gate saved us from arguing about it later.
- MCP over Forge gives coding agents the same rules the merge gate uses, so a violation can be fixed before a pull request exists.

## What's next

- Run the Teamwork Graph queries from the deployed app for issue-to-ADR and ADR-to-owner lookups, replacing the REST fallback.
- Post the verdict as a Bitbucket pull request comment with a citation table, a `NEEDS_REVIEW` section, an owner mention and a waiver link.
- Finish live checks of the issue panel waiver, the Contract Agent on Jira assignment, and the `get-governing-adrs` and `get-preflight-contract` MCP tools.
- Catch SQL that is built into a variable before the call; today `raw_sql` checks only the call argument.
- More Tier 1 rule kinds and languages beyond Python and TypeScript.
- A Marketplace listing.

## Built with

Atlassian Forge (Bitbucket merge checks, Confluence triggers, Jira global page and issue panel, UI Kit, Rovo agent, Rovo MCP, Rovo agent connector, Forge Remote, Forge storage), Node.js, Python, FastAPI, tree-sitter, PostgreSQL, Neon, Render, Groq, Gemini.

## Links

- Repository: [TBD: repo URL]
- Demo video: [TBD: video URL]
- Judge setup guide: `JUDGE_SETUP.md` in the repository
