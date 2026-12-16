# Judge Setup Guide

Choose a path. Path A installs SpecFirewall on your own test site. Path B uses our hosted synthetic demo and covers the full walkthrough below.

## Path A: Install on your own test site

**Use only made-up data on a disposable test site and workspace.** All installations share one database. Other judges may see your repository names, issue keys, contracts, ADR quotes and verification runs. Matching keys or page IDs can mix records across sites. Keep private code, real customer details and secrets out of the demo. See the [privacy policy](PRIVACY.md).

1. [Install SpecFirewall Site for Jira and Confluence][site-install] on the same test site. If Jira reports a failure, check Connected apps first. In our test, retrying once resolved the initial failure.
2. [Install SpecFirewall for Bitbucket][bb-install] in a separate test workspace. For the merge demonstration, enable **SpecFirewall push verification** and set **SpecFirewall verdict** to **Required** on the destination main branch. Use exactly one Jira issue key in the branch name or PR title.

Installation and backend access are separate. If your installation needs approval, contact the team through Devpost or use Path B while you wait.

You need:

- A Jira and Confluence Cloud site where you are an organization admin. Only an organization admin can grant the Teamwork Graph scopes. Without them, Generate contract fails.
- For the Rovo agent, use a site with Rovo enabled. If your MCP client cannot see the tools, use the Judge Simulator described in step 5.
- A Bitbucket workspace where you are an admin. Enable custom merge checks in the workspace settings. On Bitbucket Free, the checks only warn. Blocking a merge requires a Required check, which needs Premium.
- **Connected apps → SpecFirewall Site → Tools → Expose tools to MCP-compatible apps** turned on for both the Jira and the Confluence entry. The setting is at the bottom of each entry's details. External MCP clients cannot see the tools until then.
- If compilation, contracts or patch checks return an authorization error, contact the team through Devpost with your test site and workspace names. Never send tokens or credentials.

### Prepare your test issue before running checks

Choose an unusual Jira project key with a random suffix. Avoid `PAY` and `SFT`. **Generate and inspect a contract before any simulator, MCP or pull request check.** Without a contract, the backend can use rules from every site.

1. In Confluence, create a page with one rule, such as "Every payment handler must call verifyIdempotencyKey before calling the gateway." Add the label `adr` and publish. Publishing a labelled page or adding the label sends the page for compilation.
2. In Jira, open an issue and use **+ → Add link** to link the page, or paste its URL from the address bar. It must contain `/pages/` and the page number; short `/wiki/x/` links are not read. SpecFirewall reads links on the issue and its parent. It keeps only current pages on the same site that carry the `adr` label and that you can view.
3. Open **SpecFirewall** in the issue. Check that the page appears under **Linked ADRs**. Select **Generate contract** and expect "Preflight contract saved."
4. Confirm the saved contract links to your page and quotes your rule. If you see unfamiliar rules, stop. Create a new page, replace the old link and regenerate. If the issue key collides, use a fresh project key. Proceed only when the contract matches.
5. Follow sections 1–5 below using your test site, production tools and your own issue key everywhere PAY-2 appears. Expect only your own ADR in step 2. Alternatively, use both diffs in the Judge Simulator with your issue key.

[site-install]: https://developer.atlassian.com/console/install/04183d0e-bf9b-4a62-86fb-4d71213978b4?signature=AYABeLlOPtmQbN8Zmjg%2BpyX6PzIAAAADAAdhd3Mta21zAEthcm46YXdzOmttczp1cy13ZXN0LTI6NzA5NTg3ODM1MjQzOmtleS83MDVlZDY3MC1mNTdjLTQxYjUtOWY5Yi1lM2YyZGNjMTQ2ZTcAuAECAQB4CxqLTo9l4lqXuFjNim1xJM%2Bp%2F3TVP9xHS2BrU5DRRucBx7glEtKqKiaEVBmaiDAlKAAAAH4wfAYJKoZIhvcNAQcGoG8wbQIBADBoBgkqhkiG9w0BBwEwHgYJYIZIAWUDBAEuMBEEDH9vAC%2FjiZYxoSN%2BHgIBEIA7ba5yAJWxv4LQpRIo2MkSOl4qoku1UW5BibodU%2FjWMkpbB1dehnGA84lfQ2Hpe6sMYDZ%2FMLdXtcfIFNsAB2F3cy1rbXMAS2Fybjphd3M6a21zOmV1LXdlc3QtMTo3MDk1ODc4MzUyNDM6a2V5LzQ2MzBjZTZiLTAwYzMtNGRlMi04NzdiLTYyN2UyMDYwZTVjYwC4AQICAHi9bVMAkme4qVQX1fQHo6ePw3H40A7cGfz7yrmSfBWMXgH%2B1CRP7TfVj%2BBBsWEChZt6AAAAfjB8BgkqhkiG9w0BBwagbzBtAgEAMGgGCSqGSIb3DQEHATAeBglghkgBZQMEAS4wEQQM6nrgFhd1WkorVzt7AgEQgDsT7b9kCS7GpT5H9NcYLEjPGqa%2BdvoGT4oNg%2FcrqW4zfI%2FXZlgajLIJTRJMRJvUTootsXGwss3rVH0OGAAHYXdzLWttcwBLYXJuOmF3czprbXM6dXMtZWFzdC0xOjcwOTU4NzgzNTI0MzprZXkvNmMxMjBiYTAtNGNkNS00OTg1LWI4MmUtNDBhMDQ5NTJjYzU3ALgBAgIAeDYASx0XCjkny4iLV6vz%2BKtEGSGT6kdt0QRpkn6D%2FlVEAcaXSQwpGj%2FEkHObVJCbVsEAAAB%2BMHwGCSqGSIb3DQEHBqBvMG0CAQAwaAYJKoZIhvcNAQcBMB4GCWCGSAFlAwQBLjARBAx45RddZSTo7dt0z6MCARCAO6JbI9%2BlFO3SV1nyk%2FyA6dwBMvvZGpNVHGkhxmVhh%2BdJngGDPmodgLw5eQg5%2FgrBG%2F%2F4EKpjoOO6%2FOzFAgAAAAAMAAAQAAAAAAAAAAAAAAAAANoagwa7D%2FBDvLYE2R94EBD%2F%2F%2F%2F%2FAAAAAQAAAAAAAAAAAAAAAQAAADJrNB1zRtxI%2Ft0SkFoyiVX1dyxTEq5WvTv7GrSV9mWyt1%2BpAaMFFpJ5vpnDptUPx4wLVxBb7LnXlXJKeCn8BnG2IGs%3D&product=jira&product=confluence
[bb-install]: https://developer.atlassian.com/console/install/c905dd88-58e5-4d6c-8199-88f86ca0ad84?signature=AYABeL6%2FVwxR%2BQHOvHdascJxSNsAAAADAAdhd3Mta21zAEthcm46YXdzOmttczp1cy13ZXN0LTI6NzA5NTg3ODM1MjQzOmtleS83MDVlZDY3MC1mNTdjLTQxYjUtOWY5Yi1lM2YyZGNjMTQ2ZTcAuAECAQB4CxqLTo9l4lqXuFjNim1xJM%2Bp%2F3TVP9xHS2BrU5DRRucBKamoXpDB9CxokYYEI4yyYgAAAH4wfAYJKoZIhvcNAQcGoG8wbQIBADBoBgkqhkiG9w0BBwEwHgYJYIZIAWUDBAEuMBEEDJf%2BC6uduBs%2Bhy1gqwIBEIA7wM3hARylNdi14SJLRi7C1ryD%2F5vsmFnibEpVE4GR1vcZ%2Fjai%2BLtNGXc3pVIKJWP6jD7qDj64W0Z4aygAB2F3cy1rbXMAS2Fybjphd3M6a21zOmV1LXdlc3QtMTo3MDk1ODc4MzUyNDM6a2V5LzQ2MzBjZTZiLTAwYzMtNGRlMi04NzdiLTYyN2UyMDYwZTVjYwC4AQICAHi9bVMAkme4qVQX1fQHo6ePw3H40A7cGfz7yrmSfBWMXgExyLo7k90QcCbfqhgsRxc5AAAAfjB8BgkqhkiG9w0BBwagbzBtAgEAMGgGCSqGSIb3DQEHATAeBglghkgBZQMEAS4wEQQMIgIkKyiC1%2BVbUad4AgEQgDun2U%2FUlYMQIKL6l7xvV4z1EXeh7Qhekj%2F%2BeLB%2ByJZV8284fL13paa4I6NCyh8eOJBF6aVNe%2FVacpcURAAHYXdzLWttcwBLYXJuOmF3czprbXM6dXMtZWFzdC0xOjcwOTU4NzgzNTI0MzprZXkvNmMxMjBiYTAtNGNkNS00OTg1LWI4MmUtNDBhMDQ5NTJjYzU3ALgBAgIAeDYASx0XCjkny4iLV6vz%2BKtEGSGT6kdt0QRpkn6D%2FlVEARFnZC%2BoUkWPjoVzMY8kbN0AAAB%2BMHwGCSqGSIb3DQEHBqBvMG0CAQAwaAYJKoZIhvcNAQcBMB4GCWCGSAFlAwQBLjARBAxdi9T3V3n0nFeWUjwCARCAOyJy44stthgQOQQv8Zr0ztNQyud4WsBZOHVH8awOQJ8JoYL4SQWn4EGh2siIS6TYv2lVQQEn2iyk11iLAgAAAAAMAAAQAAAAAAAAAAAAAAAAAHOILvUCsiCuiSK3bAjwver%2F%2F%2F%2F%2FAAAAAQAAAAAAAAAAAAAAAQAAADKDWAoiKGQS2y8CFyoc60wVhqcF6SfMp%2Bz3skBOATq4LrmHogJablizGpVB01RtGpRo5I0xMvZReq%2F8WcbVUkrb1jc%3D&product=bitbucket

If an installation fails without a reason, try it again. The assignable Contract Agent works only on the hosted demo.

## Path B: Use the hosted demo

Use the hosted synthetic demo on one-atlas-zhii. You need an Atlassian account that the team has invited to the site, with access to [PAY-2](https://one-atlas-zhii.atlassian.net/browse/PAY-2), its parent PAY-1 and the PAYARCH pages. To request access, send the email address of your Atlassian account to the contact email in our Devpost submission. The team invites that account to one-atlas-zhii with Jira and Confluence access. To see the merge gate as well, also ask for access to the one-atlas-zhii Bitbucket workspace. Judges who only follow this walkthrough get Jira and Confluence access only. The two patch checks save verification runs. They require no repository changes, approval or merge.

## 1. Connect the Forge MCP tools

Use the existing SpecFirewall connection if present. Otherwise add this remote MCP server in your client and complete Atlassian OAuth, site selection and first-use consent.

```text
https://mcp.atlassian.com/forge/04183d0e-bf9b-4a62-86fb-4d71213978b4
```

Confirm all four tools below appear. For the hosted demo, select `anurag-dev` on one-atlas-zhii. Some clients display underscores, for example `get_governing_adrs_anurag_dev`. If tools are missing, ask the site admin to check **Connected apps → SpecFirewall Site → Tools → Expose tools to MCP-compatible apps** and the active app version.

If a tool keeps asking for consent after you accept, open Rovo chat on the site, choose the SpecFirewall agent and ask for the ADRs linked to your issue. Then call the tool again.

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
@@ -0,0 +1,7 @@
+async function createPayment(request) {
+  const stored = await verifyIdempotencyKey(request.idempotencyKey);
+  if (stored) {
+    return stored;
+  }
+  return gateway.charge(request);
+}
~~~

Expect a new run ID and **PASS** if no other blocking or review findings remain. If a finding persists, inspect its rule and line. NEEDS_REVIEW means evidence could not be validated. TIER2_UNAVAILABLE means only deterministic checks decided the result. Repeat later for a full semantic demonstration.

For a visual alternative, open **Jira → Apps → SpecFirewall Control Tower → Judge Simulator**, select PAY-2 and run the same diffs. This also saves runs.

Leave `request-adr-waiver` unused during judging. It posts a Jira comment. Approval requires an eligible Bitbucket run and an authorized human. See [QA Pass A](shared/release_qa.md) for the separate merge demonstration and [README](README.md#local-setup) for local setup.
