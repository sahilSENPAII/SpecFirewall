# Judge Setup Guide

Use the hosted synthetic demo on one-atlas-zhii. You need a team-provided account with access to [PAY-2](https://one-atlas-zhii.atlassian.net/browse/PAY-2), its parent PAY-1 and the PAYARCH pages. The two patch checks save verification runs. They require no repository changes, approval or merge.

## 1. Connect the Forge MCP tools

Use the existing SpecFirewall connection if present. Otherwise add this remote MCP server in your client and complete Atlassian OAuth, site selection and first-use consent.

```text
https://mcp.atlassian.com/forge/04183d0e-bf9b-4a62-86fb-4d71213978b4
```

Confirm all four tools below appear. Clients may replace hyphens with underscores and append an environment suffix. Select anurag-dev for this walkthrough. If tools are missing, ask the site admin to check **Connected apps → SpecFirewall Site → Tools → Expose tools to MCP-compatible apps** and the active app version.

## 2. Find the governing decisions

Ask the client to call `get-governing-adrs` with `issue_key` set to `PAY-2`. Expect ADR-001 through ADR-005 across the issue and its parent. Open ADR-002 and find the rule requiring verifyIdempotencyKey before a gateway call. Missing pages warrant a permissions, link and label check.

## 3. Inspect the saved contract

Call `get-preflight-contract` for PAY-2. Compare the ADR-002 version and quote with Confluence. Check the blocking checklist. If the contract is absent, stale or incomplete, pause and ask the demo host to verify compilation and use **PAY-2 → SpecFirewall → Generate contract**. Read the saved snapshot again before proceeding.

## 4. Check a violating patch

Call `preflight-check-patch` with `issue_key` set to `PAY-2` and the following text as `unified_diff`. Send the diff without Markdown fences.

~~~diff
--- /dev/null
+++ b/services/payments/typescript/demo.ts
@@ -0,0 +1,3 @@
+function createPayment(request) {
+  return gateway.charge(request);
+}
~~~

Expect **BLOCKED**. Record the run ID and Tier 2 status. Inspect the ADR-002 rule ID, exact quotation and location in demo.ts. The handler charges without checking the key.

## 5. Fix the handler and retry

Call the same tool with PAY-2 and this replacement diff.

~~~diff
--- /dev/null
+++ b/services/payments/typescript/demo.ts
@@ -0,0 +1,4 @@
+function createPayment(request) {
+  verifyIdempotencyKey(request.idempotencyKey);
+  return gateway.charge(request);
+}
~~~

Expect a new run ID and **PASS** if no other blocking or review findings remain. If a finding persists, inspect its rule and line. NEEDS_REVIEW means evidence could not be validated. TIER2_UNAVAILABLE means only deterministic checks decided the result. Repeat later for a full semantic demonstration.

For a visual alternative, open **Jira → Apps → SpecFirewall Control Tower → Judge Simulator**, select PAY-2 and run the same diffs. This also saves runs.

Leave `request-adr-waiver` unused during judging. It posts a Jira comment. Approval requires an eligible Bitbucket run and an authorized human. See [QA Pass A](shared/release_qa.md) for the separate merge demonstration and [README](README.md#local-setup) for local setup.
