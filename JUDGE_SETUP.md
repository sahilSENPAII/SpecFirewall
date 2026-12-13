# SpecFirewall judge walkthrough

## Before the demo

Use a team-provided account with access to PAY-2 and its PAYARCH Confluence pages. Ask the team which SpecFirewall Site environment is active. The site admin must enable MCP tools on that installation. Connect the MCP client to the team-provided Forge endpoint and complete the Atlassian sign-in and app consent prompts yourself.

Check that the client lists get-governing-adrs, get-preflight-contract, preflight-check-patch and request-adr-waiver. If only two appear, ask the team to check the deployed site app version and installation.

## Find the rules

1. Ask the client to call get-governing-adrs for PAY-2. The current fallback reads Jira remote links on the issue and parent, then checks visible Confluence pages for the adr label. An empty result means no accessible matching links were found.
2. Ask for get-preflight-contract on PAY-2. This reads an existing snapshot. If none exists, use **Generate contract** in the upgraded Jira issue panel. That action needs the saved owner query and Render access to POST /contract. Check that the resulting checklist includes payment idempotency.
3. Compare the cited version with the linked page. A snapshot can predate a page edit.

## Verify a payment patch

Ask the client to call preflight-check-patch for PAY-2 with this synthetic unified diff. Preflight records a verification run. No repository write is needed.

~~~diff
--- /dev/null
+++ b/services/payments/typescript/demo.ts
@@ -0,0 +1,3 @@
+function createPayment(request) {
+  return gateway.charge(request);
+}
~~~

Expect BLOCKED. Inspect the exact ADR-002 quote, rule ID, file and line. Then submit the corrected diff.

~~~diff
--- /dev/null
+++ b/services/payments/typescript/demo.ts
@@ -0,0 +1,4 @@
+function createPayment(request) {
+  verifyIdempotencyKey(request.idempotencyKey);
+  return gateway.charge(request);
+}
~~~

The required-call finding should disappear. Check the new run ID and inspect any remaining findings. PASS requires no other blocking or unverified findings. TIER2_UNAVAILABLE means only deterministic checks were available. NEEDS_REVIEW means a citation needs human review.

The waiver tool posts a Jira comment asking for approval. Skip it during a read-only walkthrough. A request does not approve a waiver.

## Reproduce the import checks locally

Follow the [local setup](README.md#local-setup) and select an empty, disposable PostgreSQL database for DATABASE_URL. From the repository root, run the following command.

~~~powershell
python -m pytest -q backend/tests/test_diff_imports.py backend/tests/test_import_pipeline.py
~~~

The pipeline tests compile the demo ADRs, save contract snapshots, and verify BLOCKED then PASS through the verdict cache. The model is mocked. The tests roll back their database transactions.

For a hosted import demo, confirm the contract contains the new deterministic rules for ADR-001 and ADR-004. An unchanged body can reuse cached compilation even when its version increases. A new compilation does not rewrite existing contracts.

Use the [release QA checklist](shared/release_qa.md) to verify Bitbucket enforcement and the waiver flow after the judge walkthrough.
