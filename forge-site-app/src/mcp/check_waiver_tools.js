/** MCP tools: preflight-check-patch and request-adr-waiver. */

import api, { route } from "@forge/api";
import { callBackend } from "../backend.js";
import { groupByQuote } from "../findings.js";

export async function preflightCheckPatch(payload) {
  const { data: run, error } = await callBackend("/verify-diff", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ issue_key: payload.issue_key, source: "mcp_ide", unified_diff: payload.unified_diff }),
  });
  if (error) return `SpecFirewall could not check the patch: ${error}.`;
  const lines = [`SpecFirewall preflight for ${payload.issue_key}: ${run.status} (run ${run.run_id}, tier2_status ${run.tier2_status})`];
  if (run.violations.length) lines.push("Violations:", ...groupByQuote(run.violations).map(citation));
  if (run.needs_review.length) lines.push("Needs review (the ADR citation could not be validated):", ...groupByQuote(run.needs_review).map(citation));
  lines.push(run.violations.length || run.needs_review.length
    ? "Fix the violations above and call preflight-check-patch again before opening a PR."
    : "No ADR violations found. You can open the PR.");
  return lines.join("\n");
}

// Only asks for a waiver. The ADR owner approves it in the issue panel, which calls POST /waiver.
export async function requestAdrWaiver(payload) {
  const { issue_key: issueKey, run_id: runId, adr_page_id: adrPageId, reason } = payload;
  const { data: contract, error } = await callBackend(`/contract/${encodeURIComponent(issueKey)}/latest`);
  const owner = contract?.owners.find((entry) => entry.adr_page_id === adrPageId);
  const request = { type: "text", text: `SpecFirewall waiver requested for ADR page ${adrPageId} on verification run ${runId}.` };
  const body = {
    type: "doc",
    version: 1,
    content: [
      {
        type: "paragraph",
        content: owner
          ? [{ type: "mention", attrs: { id: owner.account_id, text: `@${owner.display_name}` } }, { type: "text", text: " " }, request]
          : [request, { type: "text", text: " No ADR owner was found to mention." }],
      },
      { type: "paragraph", content: [{ type: "text", text: `Reason: ${reason}` }] },
      { type: "paragraph", content: [{ type: "text", text: "Nothing is waived yet. The ADR owner approves this in the SpecFirewall issue panel." }] },
    ],
  };
  const response = await api.asUser().requestJira(route`/rest/api/3/issue/${issueKey}/comment`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({ body }),
  });
  if (!response.ok) return `Could not request the waiver: Jira returned ${response.status} for the comment on ${issueKey}.`;
  if (owner) return "waiver requested, pending owner approval";
  return `waiver requested, pending owner approval. The comment mentions no one because no ADR owner was found (${error ?? `the latest contract for ${issueKey} lists no owner for ADR page ${adrPageId}`}).`;
}

function citation({ quote, findings }) {
  const items = findings.map((item) => `  - ${item.file}:${item.line} ${item.severity} ${item.rule_id}: ${item.message}`);
  return [`- ADR quote: "${quote}"`, ...items].join("\n");
}
