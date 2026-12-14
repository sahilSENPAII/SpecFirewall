import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";

const requestTeamworkGraph = mock.fn();
mock.module("@forge/api", { defaultExport: { asUser: () => ({ requestTeamworkGraph }) } });
const client = await import("../src/twg/client.js");
const { queryAdrOwners } = await import("../src/twg/query_owners.js");

const row = columns => ({ node: { columns: Object.entries(columns).map(([key, value]) => ({ key, value })) } });
const page = (edges, endCursor = null) => Response.json({
  data: { customQuery: { edges, pageInfo: { hasNextPage: endCursor !== null, endCursor } } },
});
const failure = code => Response.json({ data: { customQuery: null }, errors: [{ message: code, extensions: { code } }] });
const user = (accountId, name) => ({ id: "ari:cloud:identity::user/" + accountId, data: { accountId, name } });
const teams = (...names) => ({ nodes: names.map(displayName => ({ data: { displayName } })) });
const replies = (...responses) => requestTeamworkGraph.mock.mockImplementation(() => responses.shift());

beforeEach(() => {
  requestTeamworkGraph.mock.resetCalls();
  process.env.TWG_ADR_OWNERS_QUERY_KEY = "key-1";
});

test("pagination follows the cursor to the end, including short pages", async () => {
  replies(page([row({ n: 1 })], "c1"), page([], "c2"), page([row({ n: 2 }), row({ n: 3 })]));
  const rows = await client.requestTeamworkGraph("query Q", { queryKey: "k" });
  assert.deepEqual(rows, [{ n: 1 }, { n: 2 }, { n: 3 }]);
  assert.deepEqual(requestTeamworkGraph.mock.calls.map(c => c.arguments), [
    ["query Q", { queryKey: "k", after: null }],
    ["query Q", { queryKey: "k", after: "c1" }],
    ["query Q", { queryKey: "k", after: "c2" }],
  ]);
});

test("an empty result returns no rows", async () => {
  replies(page([]));
  assert.deepEqual(await client.requestTeamworkGraph("query Q", {}), []);
});

test("429, 5xx, QUERY_NOT_FOUND and PERMISSION_RATE_LIMITED are retried until success", async () => {
  replies(new Response(null, { status: 429 }), failure("QUERY_NOT_FOUND"), page([row({ n: 1 })]));
  assert.deepEqual(await client.requestTeamworkGraph("query Q", {}), [{ n: 1 }]);
  replies(new Response(null, { status: 503 }), page([]));
  assert.deepEqual(await client.requestTeamworkGraph("query Q", {}), []);
  replies(failure("PERMISSION_RATE_LIMITED"), page([row({ n: 2 })]));
  assert.deepEqual(await client.requestTeamworkGraph("query Q", {}), [{ n: 2 }]);
  assert.equal(requestTeamworkGraph.mock.callCount(), 7);
});

test("retries stop after three attempts", async () => {
  replies(...[1, 2, 3].map(() => new Response(null, { status: 502 })));
  await assert.rejects(client.requestTeamworkGraph("query Q", {}), /HTTP 502/);
  assert.equal(requestTeamworkGraph.mock.callCount(), 3);
});

test("other failures throw readable errors without retrying", async () => {
  replies(failure("NOT_OWNER"));
  await assert.rejects(client.requestTeamworkGraph("query Q", {}), /Teamwork Graph query failed: NOT_OWNER/);
  replies(new Response(null, { status: 403 }));
  await assert.rejects(client.requestTeamworkGraph("query Q", {}), /HTTP 403/);
  assert.equal(requestTeamworkGraph.mock.callCount(), 2);
});

test("owner query requires the query key and cloud ID", async () => {
  delete process.env.TWG_ADR_OWNERS_QUERY_KEY;
  await assert.rejects(queryAdrOwners(["1"], "cloud"), /TWG_ADR_OWNERS_QUERY_KEY is not set/);
  process.env.TWG_ADR_OWNERS_QUERY_KEY = "key-1";
  await assert.rejects(queryAdrOwners(["1"]), /cloud ID/);
  assert.equal(requestTeamworkGraph.mock.callCount(), 0);
});

test("owner map uses the owner, falls back to the author and omits pages missing from the graph", async () => {
  const graph = {
    1: page([row({ owner: user("a1", "Ana"), author: user("b1", "Ben"), owner_teams: teams("Payments", "Core"), author_teams: teams("Web") })]),
    2: page([row({ owner: null, author: user("b2", "Bo"), owner_teams: teams(), author_teams: teams("Search") })]),
    3: page([row({ owner: user("c3", "Cy"), author: null, owner_teams: teams(), author_teams: teams() })]),
    4: page([]),
  };
  requestTeamworkGraph.mock.mockImplementation((_, variables) => graph[variables.queryParams.pageAri.split("/")[1]]);
  assert.deepEqual(await queryAdrOwners(["1", "2", "3", "4"], "cloud-9"), {
    1: { account_id: "a1", display_name: "Ana", team: "Core" },
    2: { account_id: "b2", display_name: "Bo", team: "Search" },
    3: { account_id: "c3", display_name: "Cy", team: "" },
  });
  const [query, variables] = requestTeamworkGraph.mock.calls[0].arguments;
  assert.match(query, /customQuery\(queryKey: \$queryKey, queryParams: \$queryParams, first: 25, after: \$after\)/);
  assert.doesNotMatch(query, /\bid data\b/);
  assert.deepEqual(variables, { queryKey: "key-1", queryParams: { pageAri: "ari:cloud:confluence:cloud-9:page/1" }, after: null });
});

test("preferred owner teams pick the first listed team the owner belongs to, else the first by name", async () => {
  requestTeamworkGraph.mock.mockImplementation(() => page([row({ owner: user("a1", "Ana"), owner_teams: teams("Payments Platform", "AWS Support", "Core") })]));
  const teamFor = async preferred => {
    if (preferred === undefined) delete process.env.PREFERRED_OWNER_TEAMS;
    else process.env.PREFERRED_OWNER_TEAMS = preferred;
    return (await queryAdrOwners(["1"], "cloud-9"))[1].team;
  };
  assert.equal(await teamFor(" payments platform "), "Payments Platform");
  assert.equal(await teamFor("Core, Payments Platform"), "Core");
  assert.equal(await teamFor("Search,Web"), "AWS Support");
  assert.equal(await teamFor(undefined), "AWS Support");
  delete process.env.PREFERRED_OWNER_TEAMS;
});
