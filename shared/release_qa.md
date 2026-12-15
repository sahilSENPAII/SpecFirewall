# Release QA Pass A

**Owner — Anurag · Status — A1 functional checks, A2, A3 approval and A4 passed · Live denial and Gate 2 timing pending**

Use synthetic data on one-atlas-zhii only. Record each result as PASS, FAIL or BLOCKED with a timestamp and evidence. Leave unexecuted items pending. Never record credentials or tokens.

## December 15 run · PAY-2 and PAY-5

Anurag published a temporary Context edit to ADR-002 and restored it. The panel and agent both produced V2 contracts with 23 rule entries. After restoration, MCP confirmed V3 on the page and in both refreshed contracts, with matching rules and quotations, five ADRs, five owner entries and 22 rule entries each. These counts describe the captured snapshots. After the display change in 8215fb1, count stored rules separately from visible checklist items.

Sahil enabled both checks on main in the private demo-repo-qa fork. Use that fork for repeat tests and verify both repository selectors before creating PRs. Original demo-repo PR #2 targeted an uncovered branch. The attempt to decline it was blocked by IP restrictions. Keep the original main and PR #1 unchanged.

## Prepare the session

- [ ] Confirm access to [PAY-2](https://one-atlas-zhii.atlassian.net/browse/PAY-2), [PAY-5](https://one-atlas-zhii.atlassian.net/browse/PAY-5), PAYARCH and [QA fork](https://bitbucket.org/one-atlas-zhii/demo-repo-qa). If Bitbucket denies access, ask Sahil to resolve the workspace allowlist. Continue independent checks.
- [ ] Record the actual Render revision and Forge versions. Confirm Jira and Confluence use the intended anurag-dev site app. Check [query settings](teamwork_graph.md) for TWG_ADR_LINKS_QUERY_KEY and TWG_ADR_OWNERS_QUERY_KEY. Confirm Render has A2A_JIRA_SITE, the owner query key, active installation IDs and site access to /compile-adr, /contract, /contract/{issue_key}/latest, /a2a/json-rpc, /runs, /verdict/{commit_sha}, /waiver, /verify-diff and /compliance/summary.
- [ ] In Bitbucket repository settings inspect Custom merge checks for the target. Use only the sahil-dev installation. Push verification should be enabled and optional, SpecFirewall verdict Required on merge. Confirm FAIL_OPEN is off. Do not reinstall or change settings during QA.
- [ ] Arrange a non-owner without Jira ADMINISTER permission who can read the issue and ADR, plus the live ADR owner or a Jira administrator. Use separate browser profiles. Agree on disposable PRs and targets with Sahil. A successful merge can land violating code. Use only an approved disposable target with equivalent checks for that test.

## A1 · Compile and snapshot

- [x] With team approval, publish a reversible body edit to an adr-labelled PAYARCH page linked to PAY-2. Preserve the decision text. Record version and publish time. Relabelling alone can reuse cached rules.
- [ ] Confirm the new version and changed body hash in compiled_adrs through authorized read-only evidence. Record elapsed time from publish to persistence. Gate 2 requires at most 3 seconds. If timing is unavailable, mark it unverified.
- [x] In PAY-2 open SpecFirewall → Generate contract. Read it back via MCP. Compare page version and quote. Confirm all five ADRs, owner entries and expected rules. Record actual counts and contract ID. Investigate missing pages or repeated rules.
- [x] Assign disposable PAY-5 to SpecFirewall Contract Agent. Verify the returned message and a newly saved PAY-5 contract with inherited PAY-1 decisions. Restore the agreed test edit and assignment when appropriate. After restoration verify recompilation and regenerate affected snapshots before PR checks.

## A2 · Block and cite

- [x] On an agreed disposable PR with exactly one issue key (PAY-2) in its title or branch, push a new synthetic ADR-002 violation omitting verifyIdempotencyKey before gateway.charge. Record the commit and keep the Bitbucket run ID if available.
- [x] Confirm BLOCKED, Tier 2 OK and one updated PR comment with the right commit, file, line, rule, exact quote, owner and Jira pointer. Capture it. The banner may still say ready to merge.
- [x] On a safe target, attempt Merge and confirm the Required verdict refuses it. Capture the message. Stop on unexpected acceptance. A pending verdict or access error does not prove enforcement.

## A3 · Deny, approve and verify the same SHA

- [ ] Avoid extra simulator or MCP runs during this sequence. The panel searches the latest 20 issue runs across sources. If the run is missing, obtain a fresh push verification and repeat A2.
- [ ] In PAY-2 → SpecFirewall select the blocked Bitbucket SHA. As the non-owner, enter the cited ADR page ID and a clearly labelled demo reason. Click Approve waiver. Expect explicit authorization denial, unchanged verdict and no new audit entry.
- [x] Capture the Control Tower waiver count and chain status. As the owner or Jira admin, repeat on the same run. Approval creates a permanent entry. Record the approver role, page, reason and result. Repeat for each remaining blocking or review page if applicable.
- [x] Verify OVERRIDDEN for the same run and SHA. Retry Required without pushing. Confirm acceptance only on an approved disposable target. Check the waiver count change and Audit chain verified in Control Tower. The panel shows status and validity. The PR comment may remain stale until another PR event.

## A4 · Prove an independent fix

- [x] Branch from the merged QA violation and open a separate PR with a correction that checks the idempotency key before charging. Confirm a distinct SHA and run, PASS without a waiver, updated comment and passing Required check. Recheck the previous run retains OVERRIDDEN and the chain remains valid.
- [ ] Save sanitized screenshots of the contract, cited refusal, denial, approval, corrected result and Control Tower. Record any cleanup still needed. Coordinate with Sahil before closing PRs needed for recording.

## Evidence log

| Check | Time IST | Issue / PR / SHA | Version / contract / run | Observed result and timing | Evidence or blocker |
|---|---|---|---|---|---|
| A1 panel | Dec 15 00:03 | PAY-2 | V3 / d914a3dc | Functional PASS | MCP contract read |
| A1 assignment | Dec 15 00:05 | PAY-5 | V3 / 39ee3241 | Functional PASS | Agent response and MCP read |
| A1 timing | | ADR-002 | V1 → V2 → V3 | Unverified | Neon DNS lookup failed. Contract timestamps cannot prove three-second persistence. |
| A2 | Dec 15 | [QA #1](https://bitbucket.org/one-atlas-zhii/demo-repo-qa/pull-requests/1) · PAY-2 · 8a9407de80f3 | ADR-002 · 3112961-T1-R1 | BLOCKED · Tier 2 OK · 1098 ms | [Citation at payments.ts line 11](https://bitbucket.org/one-atlas-zhii/demo-repo-qa/pull-requests/1#comment-925665457) and Required refusal screenshot |
| A3 denial | | | | Pending live | Neither teammate qualifies. Automated rejection coverage only. Use a fresh blocked run and a non-owner without ADMINISTER. |
| A3 approval and merge | Dec 15 | QA #1 · same SHA | Jira administrator via sahil-dev panel | OVERRIDDEN · merged as f88958e | Waivers increased from 1 to 2 and chain verified |
| A4 | Dec 15 | [QA #2](https://bitbucket.org/one-atlas-zhii/demo-repo-qa/pull-requests/2) · PAY-2 · 745308d54fc3 | Fresh run | PASS · 0 violations · Tier 2 OK · 2250 ms | [Verdict](https://bitbucket.org/one-atlas-zhii/demo-repo-qa/pull-requests/2#comment-925684929), merge confirmed by Anurag, 2 waivers, chain verified, prior run still OVERRIDDEN |

The live PR evidence comes from Anurag’s screenshots, comments and Control Tower report. Full run IDs were unavailable. Do not repeat the waiver to collect evidence.

Sign off only after all required outcomes are observed. Track Gate 3 latency against every seeded violation separately. Sahil owns QA Pass B.

# Release QA Pass B

**Owner — Sahil · Status — Rovo Chat and Simulator passed · MCP OAuth covered by earlier evidence · Cold start not testable · request-adr-waiver passed live**

Scope is MCP OAuth, Rovo Chat and the Simulator after cold start. Sahil ran it on December 15 IST on one-atlas-zhii with the sahil-dev site app (SpecFirewall Site). Same rules as Pass A: synthetic data only, PASS, FAIL or BLOCKED with evidence, and no credentials or tokens.

## B1 · Rovo Chat

- [x] Ask the SpecFirewall agent on sahil-dev about runs, block rate, statuses, audit chain and waivers. Compare with the Control Tower Overview.

## B2 · Simulator after cold start

- [x] Run the ADR-002, ADR-003 and compliant examples in the Judge Simulator on sahil-dev. Record verdict and time.
- [ ] Repeat after a Render cold start. Not testable. The forge-app keepalive pings /health every five minutes, so Render stayed warm and a cold start could not be reproduced. This item is not passed.

## B3 · MCP OAuth

- [x] Covered by earlier evidence and not re-run in this pass. See the evidence log.
- [x] Run request-adr-waiver live. It posts a Jira comment. Rehearse it on PAY-2 before recording scene 6b.

## Evidence log

| Check | Time IST | Issue / PR / SHA | Version / contract / run | Observed result and timing | Evidence or blocker |
|---|---|---|---|---|---|
| B1 Rovo Chat | Dec 15 | | SpecFirewall agent on sahil-dev | PASS | Answers matched Control Tower Overview: 19 runs, 53% block rate, status breakdown 8/10/1, audit chain valid, 2 waivers |
| B2 ADR-002 example | Dec 15 | | Simulator on sahil-dev | BLOCKED · 2078 ms | Measured before Render ran 712b078 (low reasoning effort) |
| B2 ADR-003 example | Dec 15 | | Simulator on sahil-dev | BLOCKED · 1994 ms | Measured before Render ran 712b078 |
| B2 compliant example | Dec 15 | | Simulator on sahil-dev | PASS · 2478 ms | Measured before Render ran 712b078 |
| B2 cold start | | | | Not testable | Render stayed warm because of the five-minute /health keepalive |
| Owner-enriched contract | Dec 15 | PAY-2 | sahil-dev / c73ae0e5 | Confirmed | 13 checklist items, 13 quotes, five Payments Platform owners, 22 stored rules |
| Owner-enriched contract | Dec 15 | PAY-2 | anurag-dev / fc1bbd9a | Confirmed | Anurag confirmed the same counts via MCP |
| B3 MCP OAuth spike | Dec 7 | | rovo:mcp spike | PASS | Claude Code called a Forge tool after the admin tools toggle, OAuth and consent |
| B3 preflight-check-patch | Dec 12 | PAY-2 | Claude Code | BLOCKED then PASS | Sahil's MCP preflight run |
| B3 MCP reads and preflight | Dec 15 | PAY-2 | Render 1478250 · 27 runs | PASS · median 1049 ms · max 1611 ms | Anurag's runs. All 18 seeded violations correct. |
| B3 preflight-check-patch | Dec 15 17:35 | PAY-2 | anurag-dev / run 11ad7530 | BLOCKED · Tier 2 OK | Claude Code via Forge MCP. 3112961-T1-R1 at demo.ts:1 and 3112961-T2-R1 at demo.ts:2, same ADR-002 quote. The external client lists only the anurag-dev tools. |
| B3 request-adr-waiver | Dec 15 17:35 | PAY-2 | anurag-dev / run 11ad7530 · page 3112961 | PASS · pending owner approval | Jira comment 84900 mentions the ADR owner with the run, page and reason. Nothing waived. Leave it unapproved. |
| B3 corrected patch | Dec 15 | PAY-2 | anurag-dev / run b68ae99b | PASS · Tier 2 OK | preflight-check-patch with verifyIdempotencyKey before gateway.charge. No violations. |
| Gate 3 timing | Dec 15 | PAY-2 | Render 1478250 · 27 runs | PASS | Same 27 MCP preflight runs |
| Gate 2 timing | | ADR edit | V8, V9 instrumented | Not met end to end | Handler 1.1–1.8 s after event delivery. Publish to stored rules 3.5–5.7 s over five samples. 3.1–3.3 s passed before Forge started the handler in V8 and V9. Details in CONTEXT.md. |

## Known display issues

- ADR-003 shows three findings with the same quote in the Simulator and the PR comment.
- Rovo "Blocked PRs" lists PR 1 once per commit. PR IDs are not scoped by repository.
- The Simulator selector is narrow until an example loads.

request-adr-waiver ran live on Dec 15, so Pass B is signed off. Record the cold start item as not testable unless a real cold start is observed.
