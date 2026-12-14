# Release QA Pass A

**Owner — Anurag · Status — A1 functional checks passed · Timing and A2–A4 pending**

Use synthetic data on one-atlas-zhii only. Record each result as PASS, FAIL or BLOCKED with a timestamp and evidence. Leave unexecuted items pending. Never record credentials or tokens.

## December 15 run · PAY-2 and PAY-5

Anurag published a temporary Context edit to ADR-002 and restored it. The panel and agent both produced V2 contracts with 23 rule entries. After restoration, MCP confirmed V3 on the page and in both refreshed contracts, with matching rules and quotations, five ADRs, five owner entries and 22 rule entries each. These counts describe the captured snapshots. After the display change in 8215fb1, count stored rules separately from visible checklist items.

Git read access returned for demo-repo. The PR source branch still pointed to 7ed5330b9d0e. Its historical run predates the refreshed contract. Confirm the open PR and target in Bitbucket before starting A2. Keep demo main unchanged.

## Prepare the session

- [ ] Confirm access to [PAY-2](https://one-atlas-zhii.atlassian.net/browse/PAY-2), [PAY-5](https://one-atlas-zhii.atlassian.net/browse/PAY-5), PAYARCH and [demo-repo PR #1](https://bitbucket.org/one-atlas-zhii/demo-repo/pull-requests/1). If Bitbucket denies access, ask Sahil to resolve the workspace allowlist. Continue independent checks.
- [ ] Record the actual Render revision and Forge versions. Confirm Jira and Confluence use the intended anurag-dev site app. Check [query settings](teamwork_graph.md) for TWG_ADR_LINKS_QUERY_KEY and TWG_ADR_OWNERS_QUERY_KEY. Confirm Render has A2A_JIRA_SITE, the owner query key, active installation IDs and site access to /compile-adr, /contract, /contract/{issue_key}/latest, /a2a/json-rpc, /runs, /verdict/{commit_sha}, /waiver, /verify-diff and /compliance/summary.
- [ ] In Bitbucket repository settings inspect Custom merge checks for the target. Use only the sahil-dev installation. Push verification should be enabled and optional, SpecFirewall verdict Required on merge. Confirm FAIL_OPEN is off. Do not reinstall or change settings during QA.
- [ ] Arrange a non-owner without Jira ADMINISTER permission who can read the issue and ADR, plus the live ADR owner or a Jira administrator. Use separate browser profiles. Agree on disposable PRs and targets with Sahil. A successful merge can land violating code. Use only an approved disposable target with equivalent checks for that test.

## A1 · Compile and snapshot

- [ ] With team approval, publish a reversible body edit to an adr-labelled PAYARCH page linked to PAY-2. Preserve the decision text. Record version and publish time. Relabelling alone can reuse cached rules.
- [ ] Confirm the new version and changed body hash in compiled_adrs through authorized read-only evidence. Record elapsed time from publish to persistence. Gate 2 requires at most 3 seconds. If timing is unavailable, mark it unverified.
- [x] In PAY-2 open SpecFirewall → Generate contract. Read it back via MCP. Compare page version and quote. Confirm all five ADRs, owner entries and expected rules. Record actual counts and contract ID. Investigate missing pages or repeated rules.
- [x] Assign disposable PAY-5 to SpecFirewall Contract Agent. Verify the returned message and a newly saved PAY-5 contract with inherited PAY-1 decisions. Restore the agreed test edit and assignment when appropriate. After restoration verify recompilation and regenerate affected snapshots before PR checks.

## A2 · Block and cite

- [ ] Inspect PR #1 first. Earlier evidence used an older contract. On an agreed disposable PR with exactly one issue key (PAY-2) in its title or branch, push a new synthetic ADR-002 violation omitting verifyIdempotencyKey before gateway.charge. Record source and target SHAs and the new Bitbucket run ID.
- [ ] Confirm BLOCKED, Tier 2 OK and one updated PR comment with the right commit, file, line, rule, exact quote, owner and Jira pointer. Capture it. The banner may still say ready to merge.
- [ ] On a safe target, attempt Merge and confirm the Required verdict refuses it. Capture the message. Stop on unexpected acceptance. A pending verdict or access error does not prove enforcement.

## A3 · Deny, approve and verify the same SHA

- [ ] Avoid extra simulator or MCP runs during this sequence. The panel searches the latest 20 issue runs across sources. If the run is missing, obtain a fresh push verification and repeat A2.
- [ ] In PAY-2 → SpecFirewall select the blocked Bitbucket SHA. As the non-owner, enter the cited ADR page ID and a clearly labelled demo reason. Click Approve waiver. Expect explicit authorization denial, unchanged verdict and no new audit entry.
- [ ] Capture the Control Tower waiver count and chain status. As the owner or Jira admin, repeat on the same run. Approval creates a permanent entry. Record the approver role, page, reason and result. Repeat for each remaining blocking or review page if applicable.
- [ ] Verify OVERRIDDEN for the same run and SHA. Retry Required without pushing. Confirm acceptance only on an approved disposable target. Check the waiver count change and Audit chain verified in Control Tower. The panel shows status and validity. The PR comment may remain stale until another PR event.

## A4 · Prove an independent fix

- [ ] Use a separate disposable PR from a clean base. Verify the violation first, then push a correction that checks the idempotency key before charging. Confirm a distinct SHA and run ID, PASS without a waiver, updated comment and passing Required check. Recheck the previous run retains OVERRIDDEN and the chain remains valid.
- [ ] Save sanitized screenshots of the contract, cited refusal, denial, approval, corrected result and Control Tower. Record any cleanup still needed. Coordinate with Sahil before closing PRs needed for recording.

## Evidence log

| Check | Time IST | Issue / PR / SHA | Version / contract / run | Observed result and timing | Evidence or blocker |
|---|---|---|---|---|---|
| A1 panel | Dec 15 00:03 | PAY-2 | V3 / d914a3dc | Functional PASS | MCP contract read |
| A1 assignment | Dec 15 00:05 | PAY-5 | V3 / 39ee3241 | Functional PASS | Agent response and MCP read |
| A1 timing | | ADR-002 | V1 → V2 → V3 | Unverified | Neon DNS lookup failed. Contract timestamps cannot prove three-second persistence. |
| A2 | | | | Pending | |
| A3 denial | | | | Pending | |
| A3 approval and merge | | | | Pending | |
| A4 | | | | Pending | |

Sign off only after all required outcomes are observed. Track Gate 3 latency against every seeded violation separately. Sahil owns QA Pass B.
