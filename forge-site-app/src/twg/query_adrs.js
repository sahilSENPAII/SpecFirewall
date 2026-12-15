/** Resolve ADRs from issue and parent remote links. */
import api, { route } from "@forge/api";
import { hasAdrLabel } from "../confluence/adr_trigger.js";
import { requestTeamworkGraph } from "./client.js";

const QUERY = `query SpecFirewall_AdrLinks($queryKey: String!, $queryParams: CypherRequestParams, $after: String) {
  customQuery(queryKey: $queryKey, queryParams: $queryParams, first: 25, after: $after) {
    edges { node { columns { key value {
      ... on CypherQueryResultNode { data { ... on JiraWorkItemRemoteLink { webUrl } } }
    } } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

export async function readIssue(key) {
  const response = await api.asUser().requestJira(route`/rest/api/3/issue/${key}?fields=parent`);
  if (!response.ok) throw new Error("Issue lookup failed");
  const issue = await response.json();
  if (issue.key !== key) throw new Error("Unexpected issue");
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

async function readLinks(client, issue, cloudId, origin) {
  const queryKey = process.env.TWG_ADR_LINKS_QUERY_KEY;
  if (queryKey && cloudId && /^\d+$/.test(issue.id)) {
    try {
      const rows = await requestTeamworkGraph(QUERY, {
        queryKey, queryParams: { id: `ari:cloud:jira:${cloudId}:issue/${issue.id}` },
      });
      const links = rows.map(row => row.link?.data?.webUrl).filter(Boolean);
      const candidates = links.map(url => ({ object: { url } }));
      const usable = candidates.filter(link => pageIdFor(link, origin));
      console.info("ADR graph lookup", { rows: rows.length, usable: usable.length });
      if (usable.length) return usable;
    } catch (error) {
      const code = error.message?.match(/(?:HTTP |query failed: )([A-Z0-9_]+)\b/)?.[1];
      console.warn("ADR graph fallback", code ?? "unavailable");
    }
  }
  const response = await client.requestJira(route`/rest/api/3/issue/${issue.key}/remotelink`);
  if (!response.ok) throw new Error("Link lookup failed");
  return response.json();
}

export async function queryLinkedAdrs(issueKey, cloudId) {
  const issue = await readIssue(issueKey);
  const client = api.asUser();
  // Jira can return a gateway URL in self. Only trust the current site's base URL.
  let origin = new URL(issue.self).origin;
  if (origin === "https://api.atlassian.com") {
    const response = await client.requestJira(route`/rest/api/3/serverInfo`);
    if (!response.ok) throw new Error("Site lookup failed");
    origin = new URL((await response.json()).baseUrl).origin;
  }
  // Jira leaves fields out when the issue has no parent.
  const parent = issue.fields?.parent;
  const ids = new Set();
  for (const item of [issue, parent].filter(item => item?.key)) {
    for (const link of await readLinks(client, item, cloudId, origin)) {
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
  console.info("ADR lookup complete", { candidates: ids.size, visible: pages.length });
  return { issue_key: issueKey, epic_key: parent?.key ?? null, adr_pages: pages };
}
