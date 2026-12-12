/** Jira and Confluence REST fallback for Query 1 until the persisted graph client is available. */
import api, { route } from "@forge/api";
import { hasAdrLabel } from "../confluence/adr_trigger.js";

export async function readIssue(key) {
  const response = await api.asUser().requestJira(route`/rest/api/3/issue/${key}?fields=parent`);
  if (!response.ok) throw new Error("Issue lookup failed");
  const issue = await response.json();
  if (issue.key !== key || !issue.fields) throw new Error("Unexpected issue");
  return issue;
}

function pageIdFor(link, origin) {
  let url;
  try {
    url = new URL(link?.object?.url);
  } catch {
    return null;
  }
  if (url.origin !== origin || !url.pathname.startsWith("/wiki/")) return null;
  const match = url.pathname.match(/\/pages\/(\d+)(?:\/|$)/);
  const id = match?.[1] ?? url.searchParams.get("pageId");
  return /^\d+$/.test(id) ? id : null;
}

async function readPage(client, id, origin) {
  const response = await client.requestConfluence(route`/wiki/api/v2/pages/${id}`);
  if ([403, 404].includes(response.status)) return null;
  if (!response.ok) throw new Error("Page lookup failed");
  const page = await response.json();
  if (page.status !== "current" || !(await hasAdrLabel(id, client))) return null;
  if (String(page.id) !== id || !page.title || !Number.isSafeInteger(page.version?.number)) {
    throw new Error("Incomplete Confluence metadata");
  }
  return {
    page_id: id, title: page.title, version: page.version.number,
    url: `${origin}/wiki/pages/viewpage.action?pageId=${id}`,
  };
}

export async function queryLinkedAdrs(issueKey) {
  const issue = await readIssue(issueKey);
  const origin = new URL(issue.self).origin;
  const parent = issue.fields.parent?.key;
  const client = api.asUser();
  const ids = new Set();
  for (const key of new Set([issueKey, parent].filter(Boolean))) {
    const response = await client.requestJira(route`/rest/api/3/issue/${key}/remotelink`);
    if (!response.ok) throw new Error("Link lookup failed");
    for (const link of await response.json()) {
      const id = pageIdFor(link, origin);
      if (id) ids.add(id);
    }
  }
  const pages = [];
  const ordered = [...ids];
  for (let i = 0; i < ordered.length; i += 4) {
    const batch = await Promise.all(ordered.slice(i, i + 4).map(id => readPage(client, id, origin)));
    pages.push(...batch.filter(Boolean));
  }
  return { issue_key: issueKey, epic_key: parent ?? null, adr_pages: pages };
}
