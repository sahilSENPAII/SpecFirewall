# SpecFirewall: demo video script

Target length 3:40, at most 4:00. Site `one-atlas-zhii.atlassian.net`, Confluence space `PAYARCH`, Jira project `PAY`, Bitbucket repo `demo-repo-qa` (a private fork of `demo-repo`). Do not push to or open a PR against `demo-repo`: its `main` and PR #1 stay unchanged. Owner: Sahil. Phase 6 draft.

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
- Codegeist rules: the video must be public on YouTube, under 5 minutes, and show the app working. No third-party trademarks and no copyrighted music. Keep other companies' names and logos out of the frame, the voiceover and the slides. That includes the ADR-004 section of the contract in the issue panel, which names third-party packages.
- Status of each section, from `CONTEXT.md` at `d3ea263` and `shared/release_qa.md`:
  - Verified live: 2 (ADR compile and Generate contract), 3 (MCP preflight on `PAY-2`), 4 (Rovo agent), 7 (Control Tower and Judge Simulator). Tier 2 is live too: all 27 recorded runs on Render `1478250` returned Tier 2 OK.
  - **[CHECK]** 5: the gate passed on `demo-repo-qa` on Dec 15, but the Bitbucket app has been redeployed since, and block, fix and merge on one PR is not recorded. Rehearse it first (see section 5).
  - **[CHECK]** 6: a Jira administrator's approval passed live on Dec 15. There is no blocked run ready for the camera. Section 6 needs a fresh one (see section 6).
- Use the `sahil-dev` apps for the issue panel, Rovo, Control Tower and Bitbucket. `anurag-dev` has its own copies of the first three. The exception is MCP: the external client lists only the `anurag-dev` tools, so use those in sections 3 and 6. Both share the same data.
- Recording order differs from edit order: record section 2 first, then section 5's blocked state, then section 4 while that pull request is still blocked, so the Rovo agent has a blocked PR to report. Then finish section 5, and only then push the separate PR for section 6.
- Compile fresh: after the last ADR edit, including restoring the page after section 2, build a fresh contract with **PAY-2 → SpecFirewall → Generate contract**. Check with `get-preflight-contract` that its ADR versions match the pages. Re-labelling alone can reuse cached rules.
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
| 2b | Make a small edit to the Context text, not the Decision or Rules, and publish. |
| 2c | `PAY-2` > SpecFirewall panel: click Generate contract, "Preflight contract saved.", then the ADR-002 section with the new version and its rules, each with its quote. |

Voiceover:

> Any Confluence page labelled `adr` is compiled when it is created, edited or labelled. A Forge trigger sends the page to our backend. Clear clauses like "must call verifyIdempotencyKey" become deterministic Tier 1 rules. Semantic clauses become Tier 2 rules for a model to judge. Every rule keeps a verbatim quote from the page, and a rule whose quote is not in the page is rejected.

Note: the saved contract in the issue panel is the screen that lists compiled rules. Wait for the new version to compile before clicking Generate contract, and cut the wait. Do not state or imply a compile time: the 3-second target (Gate 2) was not met. Restore the page text after the take.

## 3. MCP preflight from Claude Code on `PAY-2` (0:50–1:35) · Sahil

| Shot | On screen |
| --- | --- |
| 3a | Claude Code in a terminal, local clone of `demo-repo-qa` open, SpecFirewall MCP server connected. Frame the prompt and tool results only, without the client's name or logo. Prompt: "Implement createPayment for PAY-2, then run the SpecFirewall preflight check before opening a PR." |
| 3b | Claude Code writes `createPayment` that calls the gateway without `verifyIdempotencyKey`, then calls `preflight-check-patch`. |
| 3c | Tool result: `BLOCKED`, the exact ADR-002 quote, and under it `services/payments/typescript/payments.ts:<line>` with rule `3112961-T1-R1`. The Tier 2 rule `3112961-T2-R1` can appear too. Hold for two seconds. |
| 3d | Claude Code adds the `idempotencyKey` parameter, awaits `verifyIdempotencyKey(idempotencyKey)` before the gateway call and returns the stored payment if there is one, then calls the tool again. |
| 3e | Tool result: `PASS`. |

Voiceover:

> SpecFirewall exposes its checks as MCP tools through Atlassian's Forge MCP endpoint. Here a coding agent is working on PAY-2. Before opening a pull request, it calls preflight-check-patch with the issue key and its diff.
>
> Blocked. createPayment never calls verifyIdempotencyKey, and the result cites the exact sentence from ADR-002 that it breaks.
>
> The agent reads the citation, adds the key check before the gateway call, returns the stored payment on a duplicate key, and runs the check again. Pass. The violation is fixed before a pull request exists.

**[CHECK]** QA #1 and #2 already merged a `createPayment` into `demo-repo-qa` `main`. Start from a local branch at the last commit before QA #1, confirm `createPayment` is still the stub there, and push nothing. Rehearse the prompt: if the agent reads the ADRs first, it may add the check on its first try and there is no `BLOCKED` result to show. In that case, ask it to start from the violating handler in `JUDGE_SETUP.md` step 4. The fix must return the stored payment on a duplicate key, as in step 5, not throw an error.

## 4. Rovo agent (1:35–1:55) · Sahil

| Shot | On screen |
| --- | --- |
| 4a | Rovo chat, SpecFirewall agent selected. Ask "Which pull requests are blocked right now?" |
| 4b | Answer listing section 5's blocked pull request as `one-atlas-zhii/demo-repo-qa#<number>`, with `PAY-2`, the commit and the blocking ADR page ID (`3112961`, ADR-002). |
| 4c | Ask "How did we do on ADR compliance this week?" Answer with total runs, block rate, top ADR and a valid waiver chain. |

Voiceover:

> Leads can ask Rovo. The SpecFirewall agent lists the pull requests that are blocked right now and which ADR blocks them, and summarizes compliance for the week: runs, block rate, the most violated ADR, and whether the waiver audit chain is intact. It reports only what SpecFirewall recorded.

**[CHECK]** PR IDs with the repository name are new, and no recorded Rovo answer shows one yet. Check that the answer lists the new PR while it is blocked.

## 5. Bitbucket Required merge check (1:55–2:30) · Anurag

| Shot | On screen |
| --- | --- |
| 5a | Fresh `demo-repo-qa` pull request for `PAY-2` with a violating commit. SpecFirewall comment: `BLOCKED`, ADR quote, file and line. Click Merge: the Required check "SpecFirewall verdict" refuses it with the citation. |
| 5b | Push the fixed commit. "SpecFirewall push verification" runs and the comment changes to `PASS`. |
| 5c | Click Merge: the Required check passes and the pull request merges into `demo-repo-qa` `main`. |

Voiceover:

> If a violation still reaches a pull request, Bitbucket stops it. When code is pushed, SpecFirewall's Forge merge check computes a verdict for the commit and caches it. The Required check reads that verdict and blocks the merge, with the ADR it breaks.
>
> Push the fix, the verdict is recomputed, and the merge goes through. If the model is down, Tier 1 still runs and the outage alone never blocks a merge.

Setup:

- Branch from `demo-repo-qa` `main` and set the PR destination to `demo-repo-qa` `main`. PRs from the fork can default to `demo-repo`. Put `PAY-2`, and no other issue key, in the title or branch name.
- `main` already has the corrected `createPayment` from QA #2, so add a new handler, for example `refundPayment`, that calls the gateway without `verifyIdempotencyKey`. Do not just delete the existing check: Tier 1 skips changes that add no lines.
- The fixed commit must return the stored payment when `verifyIdempotencyKey` finds a duplicate key, as in `JUDGE_SETUP.md` step 5. Do not throw an error.
- The merge check runs when you click Merge. The pull request can still say it is ready to merge before that.

**[CHECK]** Rehearse on a throwaway PR up to the `PASS` comment, then decline it and open a fresh PR for the take. Confirm both checks are still enabled on `demo-repo-qa` `main`, with "SpecFirewall verdict" Required.

## 6. Issue panel waiver and audit chain (2:30–3:05) · Anurag

| Shot | On screen |
| --- | --- |
| 6a | `PAY-2` with the SpecFirewall issue panel open: Saved preflight contract, Linked ADRs, Recent runs with the fresh blocked run. |
| 6b | The new waiver request comment from `request-adr-waiver` for that run, mentioning the ADR owner. |
| 6c | Signed in as a Jira administrator, under Approve a waiver: select the blocked run, enter ADR page ID `3112961` and a reason, click Approve waiver. |
| 6d | Panel message: "Waiver recorded. Run status: OVERRIDDEN. Audit chain: valid." The run shows `OVERRIDDEN` under Recent runs. |
| 6e | Control Tower Overview, reloaded: Waivers up by one, "Audit chain verified". |

Voiceover:

> Sometimes a team needs an exception. A developer, or their agent, requests a waiver, which comments on the issue and mentions the ADR owner. Only that owner, or a Jira administrator, can approve it, here in the SpecFirewall issue panel.
>
> The approval is appended to a hash-chained audit log. Each entry's hash covers the one before it, so editing any waiver, or deleting an earlier one, breaks the chain, and SpecFirewall re-verifies the whole chain every time.

**[CHECK]** Not ready to record until there is a fresh blocked run:

- After section 5 is finished, open a second disposable PR into `demo-repo-qa` `main` with a new ADR-002 violation, for example `capturePayment`, set up as in section 5. Wait for `BLOCKED` and check that ADR-002 is the only blocking ADR, or one waiver will not clear it. Do not merge it.
- Copy its run ID from Recent runs in the panel and call `request-adr-waiver` with it and page `3112961`.
- Leave the older request on `PAY-2` (comment 84900, run `11ad7530`) unapproved. It is for an MCP run, and the panel approves only Bitbucket runs.
- The panel reads only the latest 100 runs for the issue, newest first. Make no extra MCP or simulator runs on `PAY-2` until the approval is recorded, so the blocked run stays near the top.
- Approve once, on the take. Use a clearly named reason such as "Demo waiver for PAY-2": the chain is append-only, so this entry stays.
- Do not show or claim a live refusal. Refusing anyone else is covered by automated tests only.

## 7. Control Tower and Judge Simulator (3:05–3:30) · Sahil

| Shot | On screen |
| --- | --- |
| 7a | Jira > Apps > SpecFirewall Control Tower, Overview tab, "Last 7 days": runs, block rate, `NEEDS_REVIEW` and `TIER2_UNAVAILABLE` rates, p50 and p95 latency, waivers, "Audit chain verified", runs by status, top ADRs and rules. |
| 7b | Judge Simulator tab, issue `PAY-2`. Load the ADR-003 example and click Run check: `BLOCKED`, one box for `services/checkout/python/checkout.py` with the ADR-003 quote and rule `2982151-T1-R1` on line 6. |
| 7c | Load "Compliant change", Run check: `PASS`, "No ADR violations found." |

Voiceover:

> The Control Tower is a Jira page for the whole picture: block rate, review and model-outage rates, latency, top violated ADRs, and the audit chain status.
>
> The Judge Simulator lets anyone try it. Pick an example, here SQL built with an f-string, and SpecFirewall blocks it with the exact ADR-003 quote. The compliant change passes.

## 8. Close (3:30–3:40) · Sahil

| Shot | On screen |
| --- | --- |
| 8a | Architecture slide: Confluence, Jira, Bitbucket, Rovo and MCP on the left; Forge apps; Forge Remote to the backend service; database. Plain labels, no vendor names or logos. |
| 8b | End card: "SpecFirewall · Codegeist 2026 · Sahil and Anurag" and the repository link. |

Voiceover:

> Two Forge apps, one backend service and a database, on free tiers. SpecFirewall: your ADRs, checked in the editor and at the merge button.

Optional, if time allows (about 10 seconds, for a total of 3:50): "On 37 labelled cases, our deterministic checks raised no false alarms. Recall was 0.73, or 1.00 without seven known gaps." From `shared/benchmark_results.md`: precision 1.00, and none of the 12 clean or near-miss cases was blocked. It covers Tier 1 only, offline, so do not present it as a result for the model.
