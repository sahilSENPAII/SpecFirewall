/** Query 2: resolve each ADR page's owner, or its author, and that user's team through a persisted Cypher query. */
import { requestTeamworkGraph } from "./client.js";

// The Cypher text and params schema are in shared/teamwork_graph.md.
// Node ids are not selected: the graph can return a team id as a bare UUID, which fails the @ARI check.
const QUERY = `query SpecFirewall_AdrOwners($queryKey: String!, $queryParams: CypherRequestParams, $after: String) {
  customQuery(queryKey: $queryKey, queryParams: $queryParams, first: 25, after: $after) {
    edges { node { columns { key value {
      __typename
      ... on CypherQueryResultNode { data { __typename ... on AtlassianUser { accountId name } } }
      ... on CypherQueryResultListNode { nodes { data { __typename ... on AtlassianTeam { displayName } } } }
    } } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

export async function queryAdrOwners(pageIds, cloudId) {
  const queryKey = process.env.TWG_ADR_OWNERS_QUERY_KEY;
  if (!queryKey) throw new Error("TWG_ADR_OWNERS_QUERY_KEY is not set; see shared/teamwork_graph.md");
  if (!cloudId) throw new Error("A cloud ID is required to build page ARIs");
  const preferred = (process.env.PREFERRED_OWNER_TEAMS ?? "").split(",").map(name => name.trim().toLowerCase()).filter(Boolean);
  const owners = {};
  for (const id of pageIds) {
    const rows = await requestTeamworkGraph(QUERY, {
      queryKey, queryParams: { pageAri: `ari:cloud:confluence:${cloudId}:page/${id}` },
    });
    const row = rows.find(r => r.owner?.data) ?? rows.find(r => r.author?.data);
    if (!row) continue;
    const role = row.owner?.data ? "owner" : "author";
    const user = row[role].data;
    const teams = (row[`${role}_teams`]?.nodes ?? []).map(team => team.data?.displayName).filter(Boolean);
    const team = preferred.map(name => teams.find(team => team.toLowerCase() === name)).find(Boolean) ?? teams.sort()[0] ?? "";
    owners[id] = { account_id: user.accountId, display_name: user.name, team };
  }
  return owners;
}
