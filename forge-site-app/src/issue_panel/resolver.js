import api, { route } from "@forge/api";
import { makeResolver } from "@forge/resolver";
import { callBackend } from "../backend.js";
import { readIssue, queryLinkedAdrs } from "../twg/query_adrs.js";
import { queryAdrOwners } from "../twg/query_owners.js";

const issueKey = context => context.extension.issue.key;

async function load(context) {
  const key = issueKey(context);
  await readIssue(key);
  const [contract, runs, links] = await Promise.all([
    callBackend(`/contract/${key}/latest`),
    callBackend(`/runs?${new URLSearchParams({ issue_key: key, limit: "100" })}`),
    queryLinkedAdrs(key, context.cloudId).catch(error => {
      console.warn("ADR lookup failed", error.name, error.statusCode ?? "unknown");
      return null;
    }),
  ]);
  return { contract, runs, links };
}

async function approve({ context, payload }) {
  const key = issueKey(context);
  await readIssue(key);
  const accountId = context.accountId;
  const { runId, pageId, reason } = payload;
  if (!accountId || typeof reason !== "string" || !reason.trim() || reason.length > 1000) {
    return { error: "An authenticated approver and a reason of up to 1,000 characters are required." };
  }
  const { data: runs } = await callBackend(`/runs?${new URLSearchParams({ issue_key: key, limit: "100" })}`);
  const run = runs?.find(row => row.run_id === runId && row.jira_issue_key === key);
  if (run?.source !== "bitbucket_pr" || !/^[a-f0-9]{40}$/i.test(run.commit_sha ?? "")) {
    return { error: "Select a recent Bitbucket run for this issue." };
  }
  const { data: verdict } = await callBackend(`/verdict/${run.commit_sha}`);
  if (verdict?.run_id !== runId || !["BLOCKED", "NEEDS_REVIEW"].includes(verdict.status)
      || !verdict.violations.some(item => item.adr_page_id === pageId
        && (item.severity === "BLOCK" || item.citation_valid === false))) {
    return { error: "The current verdict has no waivable finding for that ADR." };
  }
  if (typeof pageId !== "string" || !/^\d+$/.test(pageId)) return { error: "Invalid ADR page ID." };
  const client = api.asUser();
  const page = await client.requestConfluence(route`/wiki/api/v2/pages/${pageId}`);
  if (!page.ok) return { error: "The current ADR page could not be verified." };
  if ((await page.json()).ownerId !== accountId) {
    const permissions = await client.requestJira(route`/rest/api/3/mypermissions?permissions=ADMINISTER`);
    if (!permissions.ok || (await permissions.json()).permissions?.ADMINISTER?.havePermission !== true) {
      return { error: "Only the ADR owner or a Jira administrator can approve." };
    }
  }
  return callBackend("/waiver", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ run_id: runId, adr_page_id: pageId, approver_account_id: accountId, reason: reason.trim() }),
  });
}

export const handler = makeResolver({
  load: ({ context }) => load(context),
  async generateContract({ context }) {
    if (!process.env.TWG_ADR_OWNERS_QUERY_KEY) {
      return { error: "ADR owner lookup is not configured. No contract was saved." };
    }
    const links = await queryLinkedAdrs(issueKey(context), context.cloudId);
    if (!links.adr_pages.length) return { error: "Link at least one accessible ADR before saving a contract." };
    let owner_map;
    try {
      owner_map = await queryAdrOwners(links.adr_pages.map(page => page.page_id), context.cloudId);
    } catch (error) {
      const invalidAri = error?.message?.includes("did not contain valid ARI");
      console.warn("Contract owner lookup failed", invalidAri ? "INVALID_ARI" : "QUERY_FAILED");
      return { error: invalidAri
        ? "Teamwork Graph rejected an identifier during ADR owner lookup. No contract was saved. Retry once, then report the owner query error if it persists."
        : "ADR owner lookup failed. No contract was saved. Check Teamwork Graph access and retry." };
    }
    return callBackend("/contract", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...links, owner_map }),
    });
  },
  approve,
});
