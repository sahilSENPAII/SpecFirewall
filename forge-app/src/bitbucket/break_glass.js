/** Persist operator changes and every emergency allow in Forge storage. */

import { randomUUID } from "node:crypto";
import { kvs } from "@forge/kvs";

export async function auditConfiguration() {
  const flag = process.env.FAIL_OPEN;
  const actor = process.env.FAIL_OPEN_CHANGED_BY?.trim();
  const changedAt = Date.parse(process.env.FAIL_OPEN_CHANGED_AT ?? "");
  if ((flag !== "true" && flag !== "false") || !actor || !Number.isFinite(changedAt)) return false;

  const enabled = flag === "true";
  const key = `fail-open-config:${changedAt}`;
  const record = { type: "fail-open-configuration", enabled, actor, changedAt: new Date(changedAt).toISOString() };
  try {
    await kvs.set(key, record, { keyPolicy: "FAIL_IF_EXISTS" });
    console.info(JSON.stringify(record));
  } catch (error) {
    // Concurrent invocations may have already recorded this exact deployment change.
    const previous = await kvs.get(key);
    if (previous?.enabled !== enabled || previous.actor !== actor) throw error;
  }
  return enabled;
}

export async function recordEmergencyAllow(pullRequest, backendStatus) {
  if (process.env.FAIL_OPEN !== "true") return false;
  try {
    if (!(await auditConfiguration())) return false;
    const record = {
      type: "fail-open-allow",
      occurredAt: new Date().toISOString(),
      workspace: pullRequest.workspace,
      repository: pullRequest.repository,
      pullRequestId: pullRequest.id,
      commit: pullRequest.commit,
      backendStatus,
    };
    await kvs.set(`fail-open-allow:${randomUUID()}`, record);
    console.warn(JSON.stringify(record));
    return true;
  } catch {
    console.error("SpecFirewall could not persist an emergency merge audit record.");
    return false;
  }
}
