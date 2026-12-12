# SpecFirewall: demo video script

Target length 3:40, at most 4:00. Site `one-atlas-zhii.atlassian.net`, Confluence space `PAYARCH`, Jira project `PAY`, Bitbucket repo `demo-repo`. Owner: Sahil. Phase 6 draft.

## Who records what

Following the task split (both voice sections; Anurag records his parts by Dec 19), each person records the parts they built.

| # | Section | Time | Records |
| --- | --- | --- | --- |
| 1 | Opening | 0:00–0:20 | Sahil |
| 2 | ADR in Confluence compiled to rules | 0:20–0:50 | Anurag |
| 3 | MCP preflight from Claude Code on `PAY-2` | 0:50–1:35 | Sahil |
| 4 | Rovo agent | 1:35–1:55 | Sahil |
| 5 | Bitbucket Required merge check | 1:55–2:30 | Anurag |
| 6 | Issue panel waiver and audit chain | 2:30–3:05 | Anurag |
| 7 | Control Tower and Judge Simulator | 3:05–3:30 | Sahil |
| 8 | Close | 3:30–3:40 | Sahil |

## Before recording

- Everything shown must be the real deployed app on the demo site. No mock screens.
- Status of each section, from `CONTEXT.md` at `923e291`:
  - Verified live: 2 (ADR compile), 3 (MCP preflight on `PAY-2`), 4 (Rovo agent), 7 (Control Tower and Judge Simulator).
  - **[PENDING]** 5: the Required check is verified on the `merge-spike-sandbox` repo only. Run it on `demo-repo` first.
  - **[PENDING]** 6: the issue panel is built and unit tested but not checked live. It needs the site app's Render route scopes for `/verdict` and `/waiver`, which Sahil has to approve. The `sahil-dev` site installation (2.1.0) does not include the panel; record from `anurag-dev` (3.0.0) or redeploy `sahil-dev` from `main` first.
  - **[PENDING]** Confirm Render runs the Tier 2 judge from `8ef66f7` before saying anything about Tier 2 on screen.
- Recording order differs from edit order: record section 5's blocked state first and section 4 while that pull request is still blocked, so the Rovo agent has a blocked PR to report. Then finish section 5 and record section 6.
- Compile fresh: re-save or re-label the ADRs used (ADR-002, ADR-003) and build a fresh contract for `PAY-2` before recording, so the rules match the pages.
- Warm the backend: Render Free sleeps when idle. Open the Control Tower once a minute before recording.
- Use 1.1.1.1 or the macOS resolver file for `atlassian-dev.net` and `neon.tech`, or the UI Kit pages stay on the loading skeleton.
- Hide personal details: browser profile, email, other tabs, and any `.env` or terminal history.
- Record at 1920x1080, browser zoom 125%, one take per section. Sahil edits the sections together.

---

## 1. Opening (0:00–0:20) · Sahil

| Shot | On screen |
| --- | --- |
| 1a | ADR-002 open in Confluence, scrolled to the Decision section. |
| 1b | Title card: "SpecFirewall: your ADRs, enforced on every change." |

Voiceover:

> Teams write architecture decisions down in Confluence. This one says every payment handler must check an idempotency key. But nothing checks the code against it: not the reviewer, and not the AI agent writing the code. SpecFirewall turns ADRs into rules and enforces them from the editor to the merge button.

## 2. ADR in Confluence compiled to rules (0:20–0:50) · Anurag

| Shot | On screen |
| --- | --- |
| 2a | `PAYARCH` space, ADR-002 page with the `adr` label visible. |
| 2b | Edit the page (or remove and re-add the `adr` label) and publish. |
| 2c | Control Tower or contract view showing the compiled rules for ADR-002, each with its quote. |

Voiceover:

> Any Confluence page labelled `adr` is compiled when it is created, edited or labelled. A Forge trigger sends the page to our backend. Clear clauses like "must call verifyIdempotencyKey" become deterministic Tier 1 rules. Semantic clauses become Tier 2 rules for a model to judge. Every rule keeps a verbatim quote from the page, and a rule whose quote is not in the page is rejected.

Note: we have no screen that lists compiled rules directly. Use the `PAY-2` contract from `get-preflight-contract` or the issue panel if those are live by then; otherwise show the ADR-002 rule in a Judge Simulator result and say "here is that rule in use".

## 3. MCP preflight from Claude Code on `PAY-2` (0:50–1:35) · Sahil

| Shot | On screen |
| --- | --- |
| 3a | Claude Code in a terminal, `demo-repo` open, SpecFirewall MCP server connected. Prompt: "Implement createPayment for PAY-2, then run the SpecFirewall preflight check before opening a PR." |
| 3b | Claude Code writes `createPayment` that calls the gateway without `verifyIdempotencyKey`, then calls `preflight-check-patch`. |
| 3c | Tool result: `BLOCKED`, `services/payments/typescript/payments.ts:<line>`, rule `3112961-T1-R1`, and the exact ADR-002 quote. Hold for two seconds. |
| 3d | Claude Code adds the `idempotencyKey` parameter and awaits `verifyIdempotencyKey(idempotencyKey)` before the gateway call, then calls the tool again. |
| 3e | Tool result: `PASS`. |

Voiceover:

> SpecFirewall exposes its checks as MCP tools through Atlassian's Forge MCP endpoint. Here Claude Code is working on PAY-2. Before opening a pull request, it calls preflight-check-patch with the issue key and its diff.
>
> Blocked. createPayment never calls verifyIdempotencyKey, and the result cites the exact sentence from ADR-002 that it breaks.
>
> The agent reads the citation, adds the key check before the gateway call, and runs the check again. Pass. The violation is fixed before a pull request exists.

## 4. Rovo agent (1:35–1:55) · Sahil

| Shot | On screen |
| --- | --- |
| 4a | Rovo chat, SpecFirewall agent selected. Ask "Which pull requests are blocked right now?" |
| 4b | Answer listing the blocked `demo-repo` pull request, its issue key and the blocking ADR page. |
| 4c | Ask "How did we do on ADR compliance this week?" Answer with total runs, block rate, top ADR and a valid waiver chain. |

Voiceover:

> Leads can ask Rovo. The SpecFirewall agent lists the pull requests that are blocked right now and which ADR blocks them, and summarizes compliance for the week: runs, block rate, the most violated ADR, and whether the waiver audit chain is intact. It reports only what SpecFirewall recorded.

## 5. Bitbucket Required merge check (1:55–2:30) · Anurag

| Shot | On screen |
| --- | --- |
| 5a | `demo-repo` pull request for `PAY-2` with a violating commit. Merge checks panel: "SpecFirewall verdict" Required, failing, with the ADR citation. Merge button disabled. |
| 5b | Push the fixed commit. "SpecFirewall push verification" runs. |
| 5c | Merge checks panel: the verdict passes. Click Merge. |

Voiceover:

> If a violation still reaches a pull request, Bitbucket stops it. When code is pushed, SpecFirewall's Forge merge check computes a verdict for the commit and caches it. The Required check reads that verdict and blocks the merge, with the ADR it breaks.
>
> Push the fix, the verdict is recomputed, and the merge goes through. If the model is down, Tier 1 still runs and the outage alone never blocks a merge.

**[PENDING]** Run this on `demo-repo` before recording. It is verified only on the `merge-spike-sandbox` repo.

## 6. Issue panel waiver and audit chain (2:30–3:05) · Anurag

| Shot | On screen |
| --- | --- |
| 6a | Jira issue with the SpecFirewall issue panel open: preflight contract, linked ADRs, runs timeline, a blocked run. |
| 6b | The waiver request comment from `request-adr-waiver`, mentioning the ADR owner. |
| 6c | Signed in as the ADR owner, approve the waiver in the panel with a reason. |
| 6d | Run status changes to `OVERRIDDEN`; the panel shows the waiver with its hash. |
| 6e | Control Tower Overview: waiver count up by one, "Audit chain verified". |

Voiceover:

> Sometimes a team needs an exception. A developer, or their agent, requests a waiver, which comments on the issue and mentions the ADR owner. Only that owner, or a Jira administrator, can approve it, here in the SpecFirewall issue panel.
>
> The approval is appended to a hash-chained audit log. Each entry's hash covers the one before it, so editing or deleting a past waiver breaks the chain, and SpecFirewall re-verifies the whole chain every time.

**[PENDING]** The issue panel approval is not yet checked live. Check it before recording, and use a clearly named reason such as "Demo waiver for PAY-2": the chain is append-only, so this entry stays.

## 7. Control Tower and Judge Simulator (3:05–3:30) · Sahil

| Shot | On screen |
| --- | --- |
| 7a | Jira > Apps > SpecFirewall Control Tower, Overview tab, 7-day window: runs, block rate, `NEEDS_REVIEW` and `TIER2_UNAVAILABLE` rates, p50 and p95 latency, waivers, "Audit chain verified", runs by status, top ADRs and rules. |
| 7b | Judge Simulator tab, issue `PAY-2`. Load the ADR-003 example and click Run check: `BLOCKED` on `services/checkout/python/checkout.py:6` with the ADR-003 quote. |
| 7c | Load the compliant example, Run check: `PASS`. |

Voiceover:

> The Control Tower is a Jira page for the whole picture: block rate, review and model-outage rates, latency, top violated ADRs, and the audit chain status.
>
> The Judge Simulator lets anyone try it. Pick an example, here SQL built with an f-string, and SpecFirewall blocks it with the exact ADR-003 quote. The compliant change passes.

## 8. Close (3:30–3:40) · Sahil

| Shot | On screen |
| --- | --- |
| 8a | Architecture slide: Confluence, Jira, Bitbucket, Rovo and MCP on the left; Forge apps; Forge Remote to FastAPI on Render; Neon. |
| 8b | End card: "SpecFirewall · Codegeist 2026 · Sahil and Anurag" and the repository link. |

Voiceover:

> SpecFirewall is two Forge apps with a FastAPI backend and Postgres, on free tiers. Your ADRs, checked in the editor, in Rovo, and at the merge button.

Optional, if the benchmark is done and time allows: one line with [TBD: precision], [TBD: recall] and [TBD: false-block rate] on [TBD: number] labelled cases from `shared/benchmark_results.md`.
