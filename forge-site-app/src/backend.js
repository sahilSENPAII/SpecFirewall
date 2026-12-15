/** Call the SpecFirewall backend through the Forge remote, returning a readable error instead of throwing. */

import { invokeRemote } from "@forge/api";

export async function callBackend(path, init = { method: "GET" }) {
  let response;
  try {
    response = await invokeRemote("specfirewall-backend", { path, ...init });
  } catch {
    return { error: "the SpecFirewall backend could not be reached" };
  }
  if (response.status === 422) {
    const { detail } = await response.json();
    if (typeof detail === "string") return { error: detail };
  }
  if (response.status !== 200) return { error: `the SpecFirewall backend returned ${response.status}` };
  return { data: await response.json() };
}

export async function blockedPrRuns(limit = 20) {
  // A PR is blocked only if its latest run is, so fetch every status and keep the newest run per PR.
  // shortcut: only the 100 newest PR runs are read, add a latest-run-per-PR backend query if that misses PRs.
  const { data: runs, error } = await callBackend("/runs?source=bitbucket_pr&limit=100");
  if (error) return { error };
  const latest = new Map();
  for (const run of runs) if (!latest.has(run.pr_id)) latest.set(run.pr_id, run);
  return { data: [...latest.values()].filter((run) => run.status === "BLOCKED").slice(0, limit) };
}
