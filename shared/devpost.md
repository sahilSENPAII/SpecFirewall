# SpecFirewall: Devpost draft

Codegeist 2026, Apps for Software Teams category. Owner: Sahil. Phase 6 draft.

## Notes for editors (delete before submitting)

- Sources: `CONTEXT.md`, `shared/release_qa.md` (Pass A and Pass B), `shared/benchmark_results.md`, `shared/spike_results.md`, `JUDGE_SETUP.md`, `PRIVACY.md` and `ARCHITECTURE.md` on `main` at `d3ea263`. Every claim below is recorded there as built and verified, unless it is marked **[PENDING]**.
- **[PENDING]** marks a part that is built but not yet checked live, not yet built, or waiting on a team decision. Before submitting, either verify it and remove the tag or cut the sentence.
- **[TBD: ...]** marks a value that is not in this file yet. Sahil fills in the installation links, the demo video URL, the contact email and everything under Form fields. This repository is public, so enter the links and the email on the Devpost form, not here.
- Pending at the time of writing: how the backend admits judges' installations. Either the team adds each installation ID to the allowlist, or `FORGE_ALLOW_PRODUCTION_INSTALLS` is turned on for judging. After the decision, update How we built it and the install route under Testing instructions.
- In production, the site app is at 2.2.0 and the Bitbucket app at 2.2.0, and sharing is on. Both passed against the backend on test sites that the team allowlisted, the site app on Dec 16 and the Bitbucket app on Dec 17. The site app was installed from its link, where Jira needed one retry. The Bitbucket app was installed with the Forge CLI. Its link opens the right app and the workspace chooser, but nobody has completed an installation through it.
- The submission form needs, per the [official rules](https://codegeist2026.devpost.com/rules): a public YouTube video under five minutes with no third-party trademarks or copyrighted music, an installation link, setup instructions for a judge's environment, a text description, how the project meets the technology requirement, and the category and bonus prizes with a write-up for each bonus. The one-week checklist from Devpost (Dec 15) adds the App IDs, a short explanation of the category, accepted teammate invitations and the fields listed under Form fields.
- No Marketplace listing or review ticket is recorded, so the Marketplace bonus is left out.
- Put the team contact email for judge access in the submission's testing instructions. `JUDGE_SETUP.md` Path B refers judges to it and does not list an address.
- Gate 2 is written up as missed end to end, with the handler timings. Anurag agreed to this wording on Dec 15 (`CONTEXT.md`).

---

## Inspiration

Most teams write their architecture decisions down. An architecture decision record (ADR) in Confluence says, for example, that every payment handler must check an idempotency key, or that the checkout service must never write to the ledger. Then the code drifts away from it. Reviewers do not remember every ADR, new teammates have not read them, and AI coding agents have never seen them at all. The decision only matters if someone notices the violation in review.

We wanted the ADR itself to be the check. If the team has already decided something in Confluence, a pull request that breaks it should be stopped before merge, with the exact sentence it breaks, and the coding agent writing the change should be able to ask the same question before it opens the pull request.

## What it does

SpecFirewall turns ADR pages in Confluence into rules and checks code changes against them in four places.

1. **ADRs become rules.** When a page labelled `adr` is created, edited or labelled in Confluence, SpecFirewall compiles it into machine-checkable rules. Each rule carries a verbatim quote from the ADR. A rule whose quote is not found word for word in the page is rejected.
2. **Preflight from the coding agent.** SpecFirewall exposes its tools over MCP through Atlassian's Forge MCP endpoint. A coding agent such as Claude Code calls `preflight-check-patch` with a Jira issue key and a diff, and gets back `PASS` or `BLOCKED` with each violation as `file:line`, the rule and the ADR quote. The agent fixes the code and calls the tool again before it opens a pull request. Two read tools, `get-governing-adrs` and `get-preflight-contract`, return the ADRs that govern an issue and its saved contract. A fourth tool, `request-adr-waiver`, asks the ADR owner for a waiver by commenting on the Jira issue and mentioning the owner; it never approves anything itself.
3. **A merge gate in Bitbucket.** A Forge merge check computes a verdict when code is pushed to a pull request and keeps one SpecFirewall comment on the pull request up to date. The comment gives each finding's file, line, rule and exact ADR quote, the ADR owner and a pointer to the waiver panel on the Jira issue. A Required merge check reads the cached verdict for the source commit and blocks the merge on `BLOCKED` or `NEEDS_REVIEW`. We verified the gate on `demo-repo-qa`, a private fork of the demo repository.
4. **Rovo and Jira.** A Rovo agent answers questions such as "Which pull requests are blocked right now?" and "How did we do on ADR compliance this week?". The SpecFirewall Control Tower, a Jira global page, shows block rate, `NEEDS_REVIEW` and `TIER2_UNAVAILABLE` rates, latency percentiles, top violated ADRs and rules, blocked pull requests and recent runs, and confirms that the waiver audit chain is intact. Its Judge Simulator tab runs any diff against an issue's ADRs and shows the verdict with citations.

Waivers are approved only by the ADR owner (or a Jira administrator) in the SpecFirewall Jira issue panel, and each approved waiver is appended to a hash-chained audit log. Approval by a Jira administrator passed live; the refusal for anyone else is covered by automated tests.

A Rovo agent connector, the SpecFirewall Contract Agent, builds a preflight contract for a Jira issue: the ADRs that govern it, their owners, every rule with its quote, and a checklist of blocking rules. Assigning the disposable issue `PAY-5` to the agent saved a new contract with the ADRs it inherits from its parent `PAY-1`.

## How we built it

**Two Forge apps.** Bitbucket merge checks need a workspace-scoped app, and the Jira and Confluence modules need a site app, so SpecFirewall is two Forge apps on the Node.js 24 runtime.

- The Bitbucket app has two `bitbucket:mergeCheck` modules: `on-code-pushed` fetches the pull request diff, sends it to the backend for a verdict and updates the pull request comment, and `on-merge` reads the cached verdict for the source commit. It also has a `trigger` on pull request events that posts the comment, a five-minute `scheduledTrigger` that keeps the free backend awake, and an hourly audit of the break-glass setting.
- The site app has a Confluence `trigger` for page and label events, a `jira:globalPage` (the Control Tower, UI Kit), a `jira:issuePanel` (UI Kit), a `rovo:agent` with four actions, a `rovo:mcp` module exposing four actions as tools, and a `rovo:agentConnector` that speaks A2A 1.0 JSON-RPC through a Forge `endpoint`.

Both apps reach the backend through a Forge Remote with `invokeRemote`. The backend verifies the Forge Invocation Token on every route except `/health`, accepts only allowlisted app and installation IDs, and limits the site app to the routes it needs. **[PENDING: update this sentence after the decision on backend access for judges' installations]**

**Backend.** A FastAPI service in Python on Render's free tier. It compiles ADRs (`POST /compile-adr`), verifies diffs (`POST /verify-diff`), serves the cached verdict for a commit (`GET /verdict/{commit_sha}`), builds preflight contracts (`POST /contract`), records waivers (`POST /waiver`) and serves the run history and compliance summary for the Control Tower and the Rovo agent.

**Database.** Neon Postgres on the free plan holds compiled ADRs, preflight contracts, verification runs and the waiver audit log. Verdicts are cached by commit SHA, so the merge check reads a stored result instead of recomputing it.

**Tier 1: deterministic checks.** Tier 1 rules are compiled from explicit ADR clauses without a model and checked on the added lines of the diff. Python is parsed with the standard `ast` module and TypeScript with tree-sitter. Rule kinds cover required calls (for example, `createPayment` must call `verifyIdempotencyKey` before the gateway call), SQL built from strings, breaking schema changes, banned packages, imports and forbidden paths. Tier 1 always runs.

**Tier 2: the model as judge, with quote validation.** Semantic ADR clauses, such as "no synchronous payments calls from checkout", are compiled into Tier 2 rules and judged by a model on the changed hunks. We use free model APIs: Groq first, with Gemini as fallback. A Tier 2 finding counts only when its quote matches the stored ADR quote exactly and it points at lines the diff actually added. Anything else goes to `NEEDS_REVIEW` instead of counting as a violation. If both models are down, the run is marked `TIER2_UNAVAILABLE` and the verdict comes from Tier 1 alone: a model outage never blocks a merge by itself.

**Teamwork Graph.** Two persisted queries, registered in TWG Labs and run by key from the deployed site app, find the ADR pages linked to a Jira issue and its parent, and the owner and team of each ADR page. The issue panel and the `get-governing-adrs` tool use the first, with a Jira remote-link fallback, and check that each page is current, carries the `adr` label and is visible to the user. The panel uses the second to put an owner on every ADR in the contract. The checklist shows each cited ADR sentence once, while the stored contract keeps every rule for enforcement.

**Hash-chained waiver log.** Each waiver records the run, the ADR page, the approver, the reason and the time. Its hash is SHA-256 over the previous entry's hash plus a canonical JSON encoding of the entry, starting from an all-zero genesis hash. Appends take a Postgres advisory transaction lock, so two concurrent waivers cannot fork the chain. Every waiver response, the compliance summary and the Control Tower re-verify the whole chain. A run becomes `OVERRIDDEN` once every ADR page it violates has a waiver.

**Break glass.** If the backend is unreachable, the merge check blocks with "SpecFirewall backend unavailable, retry shortly". The app's operator can set the Forge variable `FAIL_OPEN` for that case only; every merge allowed this way, and every change to the setting, is written to Forge storage and logs, which still work when the backend is down. While it is on, an outage also lets through a pull request that was blocked earlier, because the check cannot read the old verdict. Automated tests cover this with simulated outages; we have not tried it in a real one.

## Challenges we ran into

- **Two apps, not one.** Bitbucket merge checks need a workspace-scoped installation, which does not fit with Jira and Confluence modules in the same app. We split SpecFirewall into a Bitbucket app and a site app and gave the backend per-app route scopes.
- **Forge tokens and installations.** The backend's installation allowlist accepts only the installation ARI form, and each environment's installation has to be listed. Every new installation meant another allowlist update before signed calls worked.
- **Bitbucket details.** The demo workspace came with IP allowlisting that blocked access until we turned it off, and the Bitbucket API returned 12-character commit hashes that the merge check had to resolve to full hashes.
- **MCP setup.** Before an external client can call Forge MCP tools, a site admin has to enable tool exposure for the installation, the client has to complete OAuth, and each user has to consent to the app's scopes. Adding Jira scopes also made the next site app deploy a major version, which needs an upgrade on every installation.
- **Teamwork Graph access.** The Teamwork Graph API is in Forge Preview and raw Cypher is closed to new apps, so queries have to be registered as persisted queries in TWG Labs by an app contributor and run by query key. A missing scope returns an empty result rather than an error, which made failures hard to tell apart from no data.
- **Compile time we do not control.** Our target was rules stored within 3 seconds of publishing an ADR, and we missed it end to end. On a test page, our trigger stored the result 1.1–1.8 s after Forge started it. From publish to stored rules took 3.5–5.7 s over five samples, and in the two samples we instrumented, 3.1–3.3 s passed before Forge started the handler. We cannot yet say how much of that is event queueing, startup or clock skew, but faster handler code alone cannot reach the target. Atlassian's documentation says these events can take up to 3 minutes to reach an app.
- **Local DNS.** Our ISP's resolver could not resolve Neon or the domain Forge serves UI Kit frames from, so pages stayed on the loading skeleton. A per-domain macOS resolver file fixed both.
- **No spend.** We set a hard rule of no paid services: Render Free, Neon Free, free model tiers and no Forge LLMs or Containers. Render Free sleeps when idle, so a Forge scheduled trigger calls `/health` every five minutes.
- **Trusting the model.** Model findings can cite rules that do not exist or quote text that is not in the ADR. We validate every quote verbatim and every cited line against the diff, and send anything that fails to `NEEDS_REVIEW`.

## Accomplishments that we're proud of

- An ADR published in Confluence is compiled into rules on the live backend, and all five demo ADRs are compiled. The compile call for ADR-002 returned 1 Tier 1 and 2 Tier 2 rules with no rejected quotes in 3,951 ms on Render, and ADR-003 compiled from a label event into 2 Tier 1 and 4 Tier 2 rules. Timing from publish to stored rules is under Challenges.
- The self-fix loop works end to end from Claude Code: on `PAY-2`, a `createPayment` without `verifyIdempotencyKey` came back `BLOCKED` with rule `3112961-T1-R1` and the exact ADR-002 quote, and the fixed patch came back `PASS`.
- On the live backend, 27 verification runs on `PAY-2` through MCP covered all 18 seeded violations, plus a synchronous payments call and two compliant changes. Every seeded violation was caught, Tier 2 was healthy on every run, and the median recorded check time was 1049 ms with a maximum of 1611 ms, inside our 2-second target. That time leaves out client transport, connection setup and saving the run. In four runs the model also returned citations that failed validation, and they went to review instead of counting as findings.
- The merge gate held on real pull requests in `demo-repo-qa`, a private fork of the demo repository. A pull request whose `createPayment` charged the gateway without `verifyIdempotencyKey` came back `BLOCKED` in 1098 ms, the PR comment cited the file, line, rule, exact ADR-002 quote and owner, and the Required merge check refused the merge. A Jira administrator then approved a waiver in the issue panel, the same commit became `OVERRIDDEN` and merged, and the Control Tower showed the waiver count go from 1 to 2 with the audit chain verified. A separate pull request with the fix came back `PASS` in 2250 ms without a waiver and merged, and the earlier run stayed `OVERRIDDEN`.
- Teamwork Graph persisted queries, run from the deployed app, now drive issue-to-ADR links and ADR owner lookup. Generate contract on `PAY-2` saved owner-enriched contracts in both development environments: five ADRs, each with a Payments Platform owner, and 13 checklist items from 22 stored rules.
- The Rovo agent answered blocked-PR and compliance questions in Rovo chat with numbers that matched the database.
- The Control Tower and all three Judge Simulator examples passed live checks: ADR-002 and ADR-003 violations `BLOCKED` with exact quotes, and the compliant change `PASS`.
- Model outages degrade to Tier 1 instead of blocking, and the waiver chain stays valid under concurrent appends; both are covered by backend tests.
- An offline benchmark of the Tier 1 checks on 37 labelled cases: 6 clean, 18 violations, 6 near misses and 7 known gaps that Tier 1 is expected to miss. Precision was 1.00 with 0 false positives, and none of the 12 clean or near-miss cases was blocked. Recall was 0.73 counting the known gaps and 1.00 without them. Tier 1 took 0.2 ms per case at p50 and 4.5 ms at p95. The benchmark makes no model calls, so it does not measure Tier 2. See `shared/benchmark_results.md`.

## What we learned

- Forge covers much more than UI: merge checks, Rovo agents, MCP tools, A2A agents and scheduled triggers are all manifest modules, and one remote backend can serve all of them.
- A model is useful for the semantic parts of an ADR, but only with a deterministic check on what it says. Verbatim quote validation turned the model from something we had to trust into something we could check.
- A merge gate has to decide what happens when it fails. Writing down the outage policy, the `NEEDS_REVIEW` path and the break-glass audit before building the gate saved us from arguing about it later.
- MCP over Forge gives coding agents the same rules the merge gate uses, so a violation can be fixed before a pull request exists.

## What's next

- Separate data per site in the backend. Today runs and contracts are keyed by issue key and compiled ADRs by page ID, so every installation shares them.
- Catch SQL that is built into a variable before the call; today `raw_sql` checks only the call argument.
- More Tier 1 rule kinds and languages beyond Python and TypeScript.
- A Marketplace listing.

## Category

**Apps for Software Teams.** SpecFirewall is for development teams that keep their architecture decisions in Confluence and review code in Bitbucket. It shows the coding agent which decision a change breaks before the pull request exists, and shows the reviewer the same decision, quoted, before the merge.

## Technology requirement

SpecFirewall is built on Forge as two apps, and it integrates with five of the listed products and capabilities:

- **Jira:** the Control Tower global page, the issue panel for contracts and waivers, and waiver request comments.
- **Confluence:** a trigger that compiles ADR pages when they are created, edited or labelled.
- **Bitbucket:** merge checks on push and on merge, and a pull request comment.
- **Rovo:** a Rovo agent with four actions, MCP tools through `rovo:mcp`, and an assignable agent connector.
- **Teamwork Graph:** two persisted queries for issue-to-ADR links and ADR owners.

The backend runs on Render and is called through Forge Remote.

## Bonus prizes

**Best Agents (Rovo and assignable agents).** The site app has a `rovo:agent` with the actions `list-blocked-prs` and `summarize-adr-compliance`, which answer questions about blocked pull requests and ADR compliance in Rovo chat, and it can also read an issue's linked ADRs and saved contract. It also has a `rovo:agentConnector`, the SpecFirewall Contract Agent, which can be assigned to a Jira work item. Assigning `PAY-5` to it saved a preflight contract with the ADRs inherited from `PAY-1`.

**Best app with Atlassian MCP.** A `rovo:mcp` module exposes four tools through Atlassian's MCP server: `get-governing-adrs`, `get-preflight-contract`, `preflight-check-patch` and `request-adr-waiver`. From Claude Code on `PAY-2`, a patch without the idempotency check came back `BLOCKED` with the rule and the exact ADR-002 quote. A waiver request posted a Jira comment mentioning the ADR owner, and the fixed patch came back `PASS`. The coding agent checks the same rules the merge gate enforces, before a pull request exists. An [agent skill](https://github.com/sahilSENPAII/SpecFirewall/blob/main/skills/specfirewall-preflight/SKILL.md) in our public repository teaches Claude Code and other agents that read `SKILL.md` files when to call each tool, how to fix a `BLOCKED` patch, and that only the ADR owner can approve a waiver.

**Best apps with Teamwork Graph integration.** SpecFirewall consumes the Teamwork Graph API through two persisted queries run by key from the deployed site app. One finds the ADR pages linked to a Jira issue and its parent; the other finds the owner and team of each ADR page. The owners go into the preflight contract, the pull request comment and waiver requests, so a violation goes to the person who owns the decision.

## Built with

Atlassian Forge (Bitbucket merge checks, Confluence triggers, Jira global page and issue panel, UI Kit, Rovo agent, Rovo MCP, Rovo agent connector, Forge Remote, Forge storage), Teamwork Graph, Node.js, Python, FastAPI, tree-sitter, PostgreSQL, Neon, Render, Groq, Gemini.

## App IDs

- SpecFirewall Site (Jira, Confluence, Rovo, Teamwork Graph): `04183d0e-bf9b-4a62-86fb-4d71213978b4`
- SpecFirewall (Bitbucket): `c905dd88-58e5-4d6c-8199-88f86ca0ad84`

## Testing instructions

There are two routes. `JUDGE_SETUP.md` has the full steps, both test patches and the expected results. Use synthetic data only: installations share one database, and ADR text and diffs go to Groq and Gemini.

**Hosted demo (covers the full walkthrough).** This uses our development installation on one-atlas-zhii, with the demo ADRs and issues already in place.

1. Send the email address of your Atlassian account to [TBD: team contact email]. We invite that account to Jira and Confluence. Ask for Bitbucket access too if you want to see the merge gate.
2. Add the remote MCP server from section 1 of `JUDGE_SETUP.md` to your client, complete the Atlassian sign-in and consent, and select the `anurag-dev` tools on one-atlas-zhii.
3. Call `get-governing-adrs` and `get-preflight-contract` with `PAY-2`. Expect ADR-001 to ADR-005 and the saved contract.
4. Call `preflight-check-patch` with `PAY-2` and the first patch in the guide. Expect `BLOCKED` with the exact ADR-002 quote. Send the second patch and expect `PASS` if no other findings remain.
5. Without an MCP client, open Jira → Apps → SpecFirewall Control Tower → Judge Simulator, select `PAY-2` and run the same patches.

Please leave `request-adr-waiver` unused, because it posts a Jira comment.

**Install on your own test site.** You need a Jira and Confluence Cloud site where you are an organization admin, and a Bitbucket workspace where you are an admin. Use a disposable site and workspace.

1. Install SpecFirewall Site on Jira and Confluence, and SpecFirewall on Bitbucket, from the installation links below.
2. For MCP, turn on Connected apps → SpecFirewall Site → Tools → Expose tools to MCP-compatible apps. The Rovo agent needs a site with Rovo enabled.
3. For the merge gate, enable custom merge checks in the Bitbucket workspace settings, then turn on "SpecFirewall push verification" and "SpecFirewall verdict" for the repository. Blocking a merge needs the verdict check set to Required, which needs Bitbucket Premium. On Bitbucket Free the checks only warn.
4. In Confluence, publish a page with one rule, such as "Every payment handler must call verifyIdempotencyKey before calling the gateway.", and the label `adr`. Add its URL to a Jira issue as a web link.
5. Open SpecFirewall in that issue, check that the page is listed under Linked ADRs and select Generate contract. Then check a patch through MCP or the Judge Simulator with your issue key. The assignable Contract Agent works only on the hosted demo.

**[PENDING: update after the decision on backend access]** The backend accepts only installation IDs that we have allowlisted, so compiling, contracts and patch checks return an authorization error on a new installation until we admit it. We tested the production apps this way on our own separate test sites. If you see that error, contact us through Devpost with your test site and workspace names. Never send tokens or credentials.

## Links

- Repository: https://github.com/sahilSENPAII/SpecFirewall
- Installation links: [TBD: site app and Bitbucket app installation links]
- Demo video: [TBD: video URL]
- Judge setup guide: https://github.com/sahilSENPAII/SpecFirewall/blob/main/JUDGE_SETUP.md

## Form fields (Sahil fills these in on Devpost; delete before submitting)

- Project start date: [TBD: Sahil. The first commit in the repository is dated Dec 6, 2026, inside the submission period.]
- Forge feedback: [TBD: Sahil]
- AI tools used: [TBD: Sahil]
- Survey questions: [TBD: Sahil]
- Eligibility checkboxes, and who submits as the team's Representative: [TBD: Sahil]
- Teammate invitation accepted by Anurag: [TBD: Sahil to confirm on Devpost]
