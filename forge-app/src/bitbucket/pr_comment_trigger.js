/** Post line-level citations, owner mentions, and waiver links on a PR. */

import api, { invokeRemote, route } from "@forge/api";
import { kvs } from "@forge/kvs";

const commitPattern = /^(?:[a-f\d]{40}|[a-f\d]{64})$/i;
const statuses = {
  PASS: "Verification passed.",
  OVERRIDDEN: "Every blocking ADR has a waiver, so the merge is allowed.",
  BLOCKED: "Merge is blocked until these violations are fixed or waived.",
  NEEDS_REVIEW: "Merge is blocked until an ADR owner reviews these findings and records a waiver.",
};

export async function postVerificationComment(event) {
  if (event?.selfGenerated) return;
  try {
    const pr = await readPullRequest(event);
    if (!pr?.issueKey) return;
    await saveComment(pr, await buildBody(pr));
  } catch (error) {
    console.error(`SpecFirewall could not update the pull request comment: ${error?.message ?? error}`);
  }
}

async function buildBody(pr) {
  const heading = `### SpecFirewall verification\n\n`;
  const commit = `\`${pr.commit.slice(0, 12)}\``;
  const retry = "This comment updates when the pull request is next updated.";
  const response = await readBackend(`/verdict/${pr.commit}`);
  if (response?.status === 404) return `${heading}Verification pending for commit ${commit}. ${retry}`;
  const verdict = response?.status === 200 ? await response.json().catch(() => null) : null;
  if (!statuses[verdict?.status] || !Array.isArray(verdict.violations)) {
    return `${heading}SpecFirewall could not read the verdict for commit ${commit}. ${retry}`;
  }

  const findings = verdict.violations.filter((finding) => finding?.citation_valid !== false);
  const review = verdict.violations.filter((finding) => finding?.citation_valid === false);
  const parts = [`${heading}**Verdict: ${verdict.status}** for commit ${commit}. ${statuses[verdict.status]}`];
  if (findings.length) parts.push(table(findings));
  if (review.length) {
    parts.push(`#### Needs review\n\nThese citations could not be validated against the ADR text.\n\n${table(review)}`);
  }
  if (verdict.status === "BLOCKED" || verdict.status === "NEEDS_REVIEW") {
    parts.push(await ownersSection(pr.issueKey, verdict.violations), waiverLink(pr.issueKey));
  }
  return parts.join("\n\n");
}

function table(findings) {
  const rows = groupByQuote(findings).flatMap((group) => group.findings.map((finding, index) => {
    const location = `${finding.file ?? ""}${finding.line ? `:${finding.line}` : ""}`;
    const quote = index ? "" : cell(group.quote);
    return `| ${quote ? `"${quote}"` : ""} | ${location ? `\`${cell(location)}\`` : ""} | ${cell(finding.rule_id)} | ${
      cell(finding.message)} |`;
  }));
  return ["| ADR quote | Location | Rule | Message |", "|---|---|---|---|", ...rows].join("\n");
}

/** Findings grouped by file and cited ADR sentence, so a sentence flagged by Tier 1 and Tier 2 shows once. */
export function groupByQuote(findings) {
  const groups = new Map();
  for (const [index, finding] of findings.entries()) {
    const quote = String(finding.quote ?? "").replace(/\s+/g, " ").trim();
    // A finding without a quote stays on its own.
    const key = quote ? `${finding.file}\n${quote}` : index;
    if (!groups.has(key)) groups.set(key, { file: finding.file, quote: finding.quote, findings: [] });
    groups.get(key).findings.push(finding);
  }
  return [...groups.values()];
}

function cell(text) {
  return String(text ?? "").replace(/\s+/g, " ").replace(/\|/g, "\\|").trim();
}

async function ownersSection(issueKey, violations) {
  const response = await readBackend(`/contract/${encodeURIComponent(issueKey)}/latest`);
  const contract = response?.status === 200 ? await response.json().catch(() => null) : null;
  const owners = Array.isArray(contract?.owners) ? contract.owners : [];
  const pages = [...new Set(violations.map((finding) => finding?.adr_page_id).filter(Boolean).map(String))];
  const lines = pages.map((page) => {
    const owner = owners.find((entry) => String(entry?.adr_page_id) === page);
    const name = owner?.account_id ? `@{${owner.account_id}}` : cell(owner?.display_name) || "owner not listed";
    return `- ADR page ${cell(page)}: ${name}`;
  });
  return `#### ADR owners\n\n${lines.join("\n") || "No ADR owners listed."}`;
}

function waiverLink(issueKey) {
  const site = process.env.JIRA_SITE?.trim();
  const issue = site && /^[a-z\d.-]+$/i.test(site) ? `[${issueKey}](https://${site}/browse/${issueKey})` : issueKey;
  return `Request or approve a waiver in the SpecFirewall panel on Jira issue ${issue}.`;
}

async function readBackend(path) {
  try {
    return await invokeRemote("specfirewall-backend", { path, method: "GET" });
  } catch {
    return null;
  }
}

async function saveComment(pr, raw) {
  // Repository UUIDs carry braces, which KVS keys do not allow.
  const key = `pr-comment:${pr.repository.replace(/[{}]/g, "")}:${pr.id}`;
  const comments = route`/2.0/repositories/${pr.workspace}/${pr.repository}/pullrequests/${pr.id}/comments`;
  const options = { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: { raw } }) };
  const existing = await kvs.get(key);
  if (existing) {
    const response = await api.asApp().requestBitbucket(
      route`/2.0/repositories/${pr.workspace}/${pr.repository}/pullrequests/${pr.id}/comments/${existing}`,
      { ...options, method: "PUT" },
    );
    if (response.ok && !(await response.json().catch(() => ({}))).deleted) return;
  }
  // shortcut: two events racing on a PR without a saved comment can each post one; add a KVS lock if that shows up.
  const response = await api.asApp().requestBitbucket(comments, { ...options, method: "POST" });
  if (!response.ok) throw new Error(`Bitbucket returned ${response.status}`);
  await kvs.set(key, (await response.json()).id);
}

async function readPullRequest(event) {
  const workspace = event?.workspace?.uuid;
  const repository = event?.repository?.uuid;
  const id = event?.pullrequest?.id;
  if (!workspace || !repository || !Number.isSafeInteger(id) || id < 1) return null;

  const response = await api.asApp().requestBitbucket(
    route`/2.0/repositories/${workspace}/${repository}/pullrequests/${id}`,
  );
  if (!response.ok) return null;
  const pr = await response.json();
  const sourceRepository = pr?.source?.repository;
  const [sourceWorkspace, sourceSlug] = sourceRepository?.uuid && sourceRepository.uuid !== repository
    ? (sourceRepository.full_name ?? "").split("/")
    : [workspace, repository];
  const commit = await resolveCommit(pr?.source?.commit?.hash, sourceWorkspace, sourceSlug);
  if (!commit) return null;

  const text = `${pr.title ?? ""} ${pr.source.branch?.name ?? ""}`.toUpperCase();
  const keys = new Set(text.match(/\b[A-Z][A-Z0-9]+-[1-9]\d*\b/g));
  return { workspace, repository, id, commit, issueKey: keys.size === 1 ? [...keys][0] : null };
}

async function resolveCommit(hash, workspace, repository) {
  if (typeof hash !== "string" || !/^[a-f\d]{7,64}$/i.test(hash)) return null;
  const prefix = hash.toLowerCase();
  if (commitPattern.test(prefix)) return prefix;
  if (!workspace || !repository) return null;

  const response = await api.asApp().requestBitbucket(
    route`/2.0/repositories/${workspace}/${repository}/commit/${prefix}`,
  );
  if (!response.ok) return null;
  const commit = await response.json();
  const fullHash = typeof commit?.hash === "string" ? commit.hash.toLowerCase() : "";
  return commitPattern.test(fullHash) && fullHash.startsWith(prefix) ? fullHash : null;
}
