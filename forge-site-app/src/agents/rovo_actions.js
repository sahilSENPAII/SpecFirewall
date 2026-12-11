/** Rovo agent actions for blocked PRs and ADR compliance summaries. */

import { callBackend } from "../backend.js";

export async function listBlockedPrs(payload) {
  const query = new URLSearchParams({ status: "BLOCKED", source: "bitbucket_pr", limit: payload?.limit ?? 20 });
  const { data: runs, error } = await callBackend(`/runs?${query}`);
  if (error) return `Could not list blocked PRs: ${error}.`;
  if (!runs.length) return "No pull requests are blocked.";
  return [
    `Blocked PRs (${runs.length}):`,
    ...runs.map((run) => `- PR ${run.pr_id} · ${run.jira_issue_key} · commit ${run.commit_sha.slice(0, 12)}`
      + ` · blocking ADR pages ${run.blocking_adr_page_ids.join(", ")} · ${age(run.created_at)} old`),
  ].join("\n");
}

export async function summarizeAdrCompliance(payload) {
  const { data: summary, error } = await callBackend(`/compliance/summary?${new URLSearchParams({ days: payload?.days ?? 7 })}`);
  if (error) return `Could not summarize ADR compliance: ${error}.`;
  const blockRate = summary.total_runs ? summary.by_status.BLOCKED / summary.total_runs : 0;
  const top = summary.top_adr_pages[0];
  const topAdr = top ? `${top.title ?? `page ${top.adr_page_id}`} (${top.block_findings} blocking findings)` : "none";
  return {
    ...summary,
    block_rate: blockRate,
    summary: `${summary.total_runs} verification runs in the last ${summary.days} days, ${Math.round(blockRate * 100)}% blocked.\n`
      + `Top ADR: ${topAdr}. Waiver chain valid: ${summary.chain_valid ? "yes" : "no"}.`,
  };
}

function age(createdAt) {
  const minutes = Math.max(0, Math.floor((Date.now() - Date.parse(createdAt)) / 60000));
  if (minutes < 60) return `${minutes}m`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}h`;
  return `${Math.floor(minutes / 1440)}d`;
}
