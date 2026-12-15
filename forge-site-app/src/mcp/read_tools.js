import { callBackend } from "../backend.js";
import { queryLinkedAdrs, readIssue } from "../twg/query_adrs.js";

const invalidKey = "Provide a Jira issue key such as PAY-2.";

function issueKey(payload) {
  const raw = payload?.issue_key;
  const key = typeof raw === "string" ? raw.trim().toUpperCase() : "";
  return /^[A-Z][A-Z0-9_]*-[1-9]\d*$/.test(key) ? key : null;
}

export async function getGoverningAdrs(payload, context) {
  const key = issueKey(payload);
  if (!key) return invalidKey;
  try {
    const { epic_key, adr_pages } = await queryLinkedAdrs(key, context?.cloudId);
    const scope = epic_key ? `${key} and parent ${epic_key}` : key;
    if (!adr_pages.length) return `No accessible ADR-labelled Confluence pages were linked to ${scope}.`;
    return [
      `Linked ADRs for ${scope}`,
      ...adr_pages.map(page => `- ${page.title} (page ${page.page_id}, version ${page.version}) ${page.url}`),
    ].join("\n");
  } catch (error) {
    // Forge turns this error into the consent prompt, so it must reach the platform.
    if (error.name === "NEEDS_AUTHENTICATION_ERR") throw error;
    return `Could not read all Jira or Confluence links for ${key}. Check access and retry.`;
  }
}

export async function getPreflightContract(payload) {
  const key = issueKey(payload);
  if (!key) return invalidKey;
  try {
    await readIssue(key);
    const { data, error } = await callBackend(`/contract/${key}/latest`);
    if (error?.endsWith("returned 404")) return `No saved contract for ${key}. Generate a preflight contract first.`;
    if (error) return `Could not read the contract for ${key}. ${error}.`;
    if (data?.issue_key !== key || !data.contract_id || !data.contract_markdown?.trim()) {
      return "The backend returned an incomplete or mismatched contract.";
    }
    return `Saved contract ${data.contract_id} for ${key} (${data.created_at})\n\n${data.contract_markdown}`;
  } catch (error) {
    if (error.name === "NEEDS_AUTHENTICATION_ERR") throw error;
    return `Could not load the contract for ${key}. Check Jira access and retry.`;
  }
}
