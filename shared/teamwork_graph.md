# Teamwork Graph

The site app (`forge-site-app`) reads Teamwork Graph through `src/twg/client.js`, which calls `api.asUser().requestTeamworkGraph` and returns only rows the calling user can see. Raw `cypherQuery` is closed to new apps, and no curated query returns both a page's owner and the owner's team, so Query 2 (`queryAdrOwners(pageIds, cloudId)` in `src/twg/query_owners.js`) runs a persisted Cypher query through `customQuery`. The API is in Forge Preview.

## ADR owner query

The query runs once per page. It returns the page owner and author, each with their teams. The code uses the owner and falls back to the author. The team is the first team by `displayName`, unless `PREFERRED_OWNER_TEAMS` picks one (see below). A page with no owner or author is left out of the map.

Cypher:

```cypher
MATCH (page:ConfluencePage {ari: $pageAri})
OPTIONAL MATCH (owner:AtlassianUser)-[:atlassian_user_owns_confluence_page]->(page)
OPTIONAL MATCH (author:AtlassianUser)-[:atlassian_user_created_confluence_page]->(page)
OPTIONAL MATCH (owner)-[:atlassian_user_is_in_atlassian_team]->(ownerTeam:AtlassianTeam)
OPTIONAL MATCH (author)-[:atlassian_user_is_in_atlassian_team]->(authorTeam:AtlassianTeam)
RETURN owner, author, collect(DISTINCT ownerTeam) AS owner_teams, collect(DISTINCT authorTeam) AS author_teams
```

Params schema:

```json
[{ "name": "pageAri", "required": true, "type": "ARI" }]
```

`pageAri` is `ari:cloud:confluence:<cloudId>:page/<pageId>`.

## Register the query

A Forge contributor to the site app registers it once:

1. Open the [TWG Labs Query Builder](https://teamwork-graph.atlassian.com/query-builder) on site `one-atlas-zhii`.
2. Paste the Cypher above and test it with a `pageAri` for a page with the `adr` label.
3. On the Saved queries tab, save it as `adr-owners` for the app `ari:cloud:ecosystem::app/04183d0e-bf9b-4a62-86fb-4d71213978b4` with the params schema above.
4. Copy the query key, which is a UUID.

Saved queries cannot be changed. To change the Cypher, save a new query and update the variable. Rows can return `QUERY_NOT_FOUND` for about a minute after the query is saved, and the client retries that error.

## Set the query key

Run this in `forge-site-app` for each environment, then redeploy that environment:

```sh
forge variables set --environment development TWG_ADR_OWNERS_QUERY_KEY <query-key>
forge variables set --environment sahil-dev TWG_ADR_OWNERS_QUERY_KEY <query-key>
forge variables set --environment anurag-dev TWG_ADR_OWNERS_QUERY_KEY <query-key>
forge variables set --environment production TWG_ADR_OWNERS_QUERY_KEY <query-key>
```

`queryAdrOwners` throws when the variable is unset.

## Preferred owner team

A user can belong to several teams, and the first by name is not always the one a contract should show. Set `PREFERRED_OWNER_TEAMS` to a comma-separated list of team display names, matched without regard to case:

```sh
forge variables set --environment sahil-dev PREFERRED_OWNER_TEAMS "Payments Platform,Checkout"
```

When the owner, or the author used in its place, belongs to a listed team, the contract shows the first listed team they belong to. Otherwise it keeps the first team by `displayName`. Unset, nothing changes. Redeploy the environment after setting it.

## Scopes

The manifest requests `read:graph:page:confluence`, `read:graph:user:atlassian` and `read:graph:team:atlassian`. Adding them makes the next deploy a major version: deploy with `forge deploy --environment <env> --approve MAJOR_VERSION_RULE`, then run `forge install --upgrade` for each installation, which an organization admin must approve. Without a granted scope, the query returns an empty result rather than an error, so every page shows owner "not listed".

## ADR link query

Save this persisted query for the SpecFirewall Site app as adr-links. Set TWG_ADR_LINKS_QUERY_KEY in the personal Forge environment to the saved UUID and redeploy. Use a Jira issue ARI built from its numeric issue ID and site cloud ID, and declare the id parameter as required with type ARI.

~~~cypher
MATCH (item:JiraWorkItem {ari: $id})-[:jira_work_item_links_jira_work_item_remote_link]->(link:JiraWorkItemRemoteLink)
RETURN link
~~~

Query 1 looks up each issue and its parent. It validates returned links against the same site's visible current Confluence pages with the adr label. It uses Jira REST when the graph query is unavailable or empty. Jira issue and remote-link graph scopes are required.

The Jira panel's Generate contract action requires a configured owner query and Render access to POST /contract. It passes the linked pages and the Query 2 owner map to the contract builder. The remote A2A agent still uses its own REST lookup.
