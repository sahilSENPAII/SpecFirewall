"""Enrich visible ADRs using the registered SpecFirewall_AdrOwners query."""

import asyncio
import logging
import os

import httpx
from starlette.concurrency import run_in_threadpool

from app.schemas import Owner


log = logging.getLogger(__name__)
QUERY = """query SpecFirewall_AdrOwners($queryKey: String!, $queryParams: CypherRequestParams, $after: String) {
  customQuery(queryKey: $queryKey, queryParams: $queryParams, first: 25, after: $after) {
    edges { node { columns { key value {
      __typename
      ... on CypherQueryResultNode { id data { __typename ... on AtlassianUser { accountId name } } }
      ... on CypherQueryResultListNode { nodes { id data { __typename ... on AtlassianTeam { displayName } } } }
    } } } }
    pageInfo { hasNextPage endCursor }
  }
}"""


async def graph_owner(http, cloud, query_key, page, account):
    variables = {"queryKey": query_key, "queryParams": {"pageAri": f"ari:cloud:confluence:{cloud}:page/{page}"}}
    seen = set()
    while True:
        response = await http.post(
            "https://api.atlassian.com/graphql/twg",
            headers={"X-Query-Context": f"ari:cloud:jira::site/{cloud}"},
            json={"query": QUERY, "variables": variables},
        )
        response.raise_for_status()
        body = response.json()
        if body.get("errors"):
            return None
        result = body["data"]["customQuery"]
        for edge in result["edges"]:
            row = {col["key"]: col["value"] for col in edge["node"]["columns"]}
            for role in ("owner", "author"):
                user = (row.get(role) or {}).get("data") or {}
                if user.get("accountId") != account or not user.get("name"):
                    continue
                nodes = (row.get(role + "_teams") or {}).get("nodes", [])
                teams = [(node.get("data") or {}).get("displayName") for node in nodes]
                return Owner(account_id=account, display_name=user["name"], team=min(filter(None, teams), default=""))
        info = result.get("pageInfo") or {}
        cursor = info.get("endCursor")
        if not info.get("hasNextPage") or not cursor or cursor in seen:
            return None
        seen.add(cursor)
        variables["after"] = cursor


def saved_owners(conn, key, parent, missing):
    # Reuse display metadata only. Current access and identity come from Confluence.
    rows = conn.execute(
        """SELECT DISTINCT ON (entry.key) entry.key, entry.value
           FROM preflight_contracts c CROSS JOIN LATERAL jsonb_each(c.owner_map_json) entry
           WHERE (c.jira_issue_key = %s OR c.epic_key = %s)
             AND entry.key = ANY(%s)
           ORDER BY entry.key, c.created_at DESC""", (key, parent, list(missing)),
    ).fetchall()
    owners = {}
    for page, data in rows:
        if isinstance(data, dict) and data.get("account_id") == missing[page]:
            try:
                owners[page] = Owner.model_validate(data)
            except ValueError:
                continue
    return owners


async def resolve_owners(http, cloud, conn, key, parent, accounts):
    query_key = os.getenv("TWG_ADR_OWNERS_QUERY_KEY")
    owners = {}
    limit = asyncio.Semaphore(4)

    async def lookup(page, account):
        try:
            async with limit:
                owner = await graph_owner(http, cloud, query_key, page, account)
            if owner:
                owners[page] = owner
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            # Never log tokens, query variables, or user data.
            return

    if query_key and accounts:
        try:
            async with asyncio.timeout(8):
                await asyncio.gather(*(lookup(page, account) for page, account in accounts.items()))
        except TimeoutError:
            pass
    live_count = len(owners)
    missing = {page: account for page, account in accounts.items() if page not in owners}
    if missing:
        owners.update(await run_in_threadpool(saved_owners, conn, key, parent, missing))
    log.info("A2A owners: graph=%d snapshot=%d missing=%d",
             live_count, len(owners) - live_count, len(accounts) - len(owners))
    return owners
