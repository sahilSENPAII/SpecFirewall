---
name: specfirewall-preflight
description: Check code changes against the Confluence architecture decision records (ADRs) linked to a Jira issue, using the SpecFirewall MCP tools. Use before opening a pull request for a Jira issue in a repository governed by SpecFirewall ADRs, and when a SpecFirewall check blocks a pull request.
---

# SpecFirewall preflight

SpecFirewall checks a diff against the ADRs linked to a Jira issue and its parent. The Bitbucket merge gate enforces the same rules, so fix violations before the pull request exists.

## Prerequisites

- Add the SpecFirewall MCP server:
  ```
  claude mcp add --transport http specfirewall https://mcp.atlassian.com/forge/04183d0e-bf9b-4a62-86fb-4d71213978b4
  ```
- Sign in with Atlassian OAuth (in Claude Code, run `/mcp`) and pick the site where SpecFirewall is installed. If the first tool call returns "User consent required", open the consent link it gives.
- A site admin must enable "Expose tools to MCP-compatible apps" for the SpecFirewall app under Connected apps. Until then the tools do not appear.

The tools are `get-governing-adrs`, `get-preflight-contract`, `preflight-check-patch` and `request-adr-waiver`. Clients may show them with underscores or an environment suffix, such as `preflight-check-patch_anurag-dev`. Use the matching tool.

## Workflow

1. Find the Jira issue key, such as `PAY-2`, in the branch name or pull request title. Use exactly one key. If there is none, or more than one, ask the user.
2. Read the rules before writing code:
   - `get-governing-adrs` with `issue_key` lists the ADR pages linked to the issue and its parent, with page ID, version and URL.
   - `get-preflight-contract` with `issue_key` returns the saved contract and checklist. If it reports no saved contract, ask the user to generate one in the SpecFirewall panel on the Jira issue.

   If the ADR versions in the contract differ from those `get-governing-adrs` lists, ask the user to regenerate the contract. Write the change so it satisfies every rule in the contract.
3. After making changes, build a unified diff of the files you changed against the base branch:
   ```
   git diff $(git merge-base <base branch> HEAD) -- <changed files>
   ```
   Run `git add -N <file>` first for new files so they appear in the diff.
4. Call `preflight-check-patch` with `issue_key` and `unified_diff` (the diff text). The first line gives the status, the run ID and `tier2_status`. Findings are grouped under each ADR quote, one per `file:line` with severity, rule ID and message.
5. Act on the result:
   - `PASS`: no blocking violation. Fix or report any listed `WARN` findings, and report any contract rule the change does not clearly meet. Then the pull request can be opened.
   - `BLOCKED`: change each cited `file:line` so the code satisfies the quoted ADR sentence. Rebuild the diff and call `preflight-check-patch` again. Repeat until `PASS`.
   - `NEEDS_REVIEW`: a model citation could not be validated. Report the items to the user. Do not reword code, split the diff or leave files out to make them go away.
   - `tier2_status` `TIER2_UNAVAILABLE`: the model checks did not run, and the status comes from the deterministic checks alone. Tell the user.
   - "SpecFirewall could not check the patch": report the error. It is not a pass.

## Rules

- Never edit ADR pages or the contract, and never bypass the check. Send the full diff of the change under the real issue key.
- Do not request a waiver on your own initiative.

## Waivers

Only if the user decides an ADR should not apply to this change:

1. Call `request-adr-waiver` with `issue_key`, `run_id` (from the preflight result), `adr_page_id` and `reason` (the user's reason). The ADR page ID is the number before `-T` in the rule ID (`3112961` in `3112961-T1-R1`), and `get-governing-adrs` lists it too.
2. The tool comments on the Jira issue and mentions the ADR owner when one is known. It approves nothing.
3. Tell the user that the ADR owner approves the waiver in the SpecFirewall panel on the Jira issue, and the run stays blocked until every blocking ADR has an approved waiver.
