/** Compute a verdict at push time and enforce it at merge time. */

import api, { invokeRemote, route } from "@forge/api";
import { kvs } from "@forge/kvs";
import { recordEmergencyAllow } from "./break_glass.js";
import { groupByQuote, postVerificationComment } from "./pr_comment_trigger.js";

const unavailable = "SpecFirewall backend unavailable, retry shortly";
const pending = "verification pending, wait for the push check or re-push";
const invalidVerdict = "SpecFirewall returned an invalid verdict.";
const tokenRejected = "backend rejected the Forge token (configuration error)";
const commitPattern = /^(?:[a-f\d]{40}|[a-f\d]{64})$/i;
const runIdPattern = /^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i;
const statuses = new Set(["PASS", "OVERRIDDEN", "BLOCKED", "NEEDS_REVIEW"]);

export async function onCodePushed(event) {
  const pr = await readPullRequest(event);
  if (!pr) return block("SpecFirewall could not read the pull request commits; retry shortly.");
  if (!pr.issueKey) return block("Add exactly one Jira issue key to the PR title or source branch.");

  let diff;
  try {
    const response = await api.asApp().requestBitbucket(
      route`/2.0/repositories/${pr.workspace}/${pr.repository}/diff/${pr.commit}..${pr.destination}?topic=true`,
    );
    if (!response.ok) return block("SpecFirewall could not read the pull request diff.");
    diff = await response.text();
  } catch {
    return block("SpecFirewall could not read the pull request diff.");
  }

  const body = JSON.stringify({
    issue_key: pr.issueKey,
    source: "bitbucket_pr",
    unified_diff: diff,
    pr_id: `${pr.name}#${pr.id}`,
    commit_sha: pr.commit,
  });
  if (Buffer.byteLength(body, "utf8") > 400 * 1024) return block("SpecFirewall cannot verify a diff of this size.");

  let response;
  try {
    response = await invokeRemote("specfirewall-backend", {
      path: "/verify-diff",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
    });
  } catch {
    return block(unavailable);
  }
  if (response.status === 401) return block(tokenRejected);
  if (isServerError(response.status)) return block(unavailable);
  if (response.status !== 200) return block("SpecFirewall could not verify this pull request.");

  const verdict = await readVerdict(response);
  if (!verdict) return block(invalidVerdict);
  try {
    // The backend indexes by SHA alone. Bind this run to the PR and target used for its diff.
    await kvs.set(runKey(verdict.run_id), pr);
  } catch {
    return block("SpecFirewall could not save the verification record; rerun the push check.");
  }
  // The PR comment trigger fires on the same push and usually reads the verdict before it exists.
  await postVerificationComment(event);
  return decision(verdict);
}

export async function onMerge(event) {
  const pr = await readPullRequest(event);
  if (!pr) return block("SpecFirewall could not read the pull request commits; retry shortly.");

  let response;
  try {
    response = await fetchVerdict(pr.commit);
  } catch (error) {
    if (isTransportError(error)) return handleOutage(pr, "transport-error");
    return block(unavailable);
  }
  if (response.status === 401) return block(tokenRejected);
  if (response.status === 404) return block(pending);
  if (isServerError(response.status)) return handleOutage(pr, response.status);
  if (response.status !== 200) return block("SpecFirewall could not retrieve a verdict.");

  const verdict = await readVerdict(response);
  if (!verdict) return block(invalidVerdict);
  try {
    const saved = await kvs.get(runKey(verdict.run_id));
    // name is a display label for the run row; runs saved before it existed must still match.
    if (!pr.issueKey || !saved || Object.keys(pr).some((key) => key !== "name" && pr[key] !== saved[key])) {
      return block(pending);
    }
  } catch {
    return block("SpecFirewall could not verify the saved run context; retry shortly.");
  }
  return decision(verdict);
}

async function fetchVerdict(commit) {
  let timer;
  // Forge can end the whole check while the backend hangs, so stop early enough for handleOutage to run.
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new DOMException("No verdict within 10 seconds", "TimeoutError")), 10_000);
  });
  try {
    return await Promise.race([
      invokeRemote("specfirewall-backend", { path: `/verdict/${commit}`, method: "GET" }),
      timeout,
    ]);
  } finally {
    clearTimeout(timer);
  }
}

async function readPullRequest(event) {
  const workspace = event?.workspace?.uuid;
  const repository = event?.repository?.uuid;
  const id = event?.pullrequest?.id;
  if (!workspace || !repository || !Number.isSafeInteger(id) || id < 1) return null;

  try {
    const response = await api.asApp().requestBitbucket(
      route`/2.0/repositories/${workspace}/${repository}/pullrequests/${id}`,
    );
    if (!response.ok) return null;
    const pr = await response.json();
    const sourceRepository = pr?.source?.repository;
    const [sourceWorkspace, sourceSlug] = sourceRepository?.uuid && sourceRepository.uuid !== repository
      ? (sourceRepository.full_name ?? "").split("/")
      : [workspace, repository];
    const [commit, destination] = await Promise.all([
      resolveCommit(pr?.source?.commit?.hash, sourceWorkspace, sourceSlug),
      resolveCommit(pr?.destination?.commit?.hash, workspace, repository),
    ]);
    if (!commit || !destination) return null;

    const text = `${pr.title ?? ""} ${pr.source.branch?.name ?? ""}`.toUpperCase();
    const keys = new Set(text.match(/\b[A-Z][A-Z0-9]+-[1-9]\d*\b/g));
    const name = pr.destination?.repository?.full_name ?? repository;
    return { workspace, repository, name, id, commit, destination, issueKey: keys.size === 1 ? [...keys][0] : null };
  } catch {
    return null;
  }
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

async function readVerdict(response) {
  try {
    const verdict = await response.json();
    return typeof verdict?.run_id === "string" && runIdPattern.test(verdict.run_id)
      && statuses.has(verdict.status) && Array.isArray(verdict.violations) ? verdict : null;
  } catch {
    return null;
  }
}

function runKey(runId) {
  return `specfirewall-run:${runId}`;
}

function isServerError(status) {
  return status >= 500 && status < 600;
}

function isTransportError(error) {
  const codes = ["ETIMEDOUT", "ECONNREFUSED", "ECONNRESET", "EHOSTUNREACH", "ENETUNREACH", "ENOTFOUND",
    "EAI_AGAIN", "UND_ERR_CONNECT_TIMEOUT", "UND_ERR_HEADERS_TIMEOUT", "UND_ERR_BODY_TIMEOUT", "UND_ERR_SOCKET"];
  // Forge reports its own failure to reach the backend as PROXY_ERR; a 4xx there is a configuration error.
  return (error?.name === "PROXY_ERR" && isServerError(error.status))
    || ["TimeoutError", "AbortError"].includes(error?.name)
    || codes.includes(error?.code) || codes.includes(error?.cause?.code);
}

async function handleOutage(pr, status) {
  if (await recordEmergencyAllow(pr, status)) {
    return { success: true, message: "SpecFirewall emergency override: backend unavailable. This allow was audited." };
  }
  return block(unavailable);
}

function decision(verdict) {
  switch (verdict.status) {
    case "PASS":
      return { success: true, message: "SpecFirewall verification passed." };
    case "OVERRIDDEN":
      return { success: true, message: "SpecFirewall verification overridden by waiver." };
    case "BLOCKED":
      return block(formatBlocked(verdict.violations));
    case "NEEDS_REVIEW":
      return block("SpecFirewall needs review. Merge remains blocked until the required waivers are recorded.");
    default:
      return block(invalidVerdict);
  }
}

function block(message) {
  return { success: false, message };
}

function formatBlocked(violations) {
  const groups = groupByQuote(violations.filter((finding) => finding?.severity === "BLOCK" && finding.citation_valid !== false));
  const citations = groups.slice(0, 3).map(({ quote, findings }) => {
    const [finding] = findings;
    const reference = [...findings.map((item) => item.rule_id), finding.adr_page_id && `ADR page ${finding.adr_page_id}`]
      .filter(Boolean).join(", ");
    const lines = [...new Set(findings.map((item) => item.line).filter(Boolean))].join(", ");
    const location = finding.file && `${finding.file}${lines ? `:${lines}` : ""}`;
    const text = typeof quote === "string" && quote.trim() ? `“${quote.trim()}”` : "";
    return [reference, location, text || finding.message].filter(Boolean).join(" · ").slice(0, 200);
  }).filter(Boolean);
  const more = groups.length > 3 ? `\n${groups.length - 3} more blocking citations.` : "";
  return ["SpecFirewall blocked this merge.", ...citations].join("\n") + more;
}
