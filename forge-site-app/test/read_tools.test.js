import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";

const invokeRemote = mock.fn();
const requestJira = mock.fn();
const requestConfluence = mock.fn();
const requestTeamworkGraph = mock.fn();
mock.module("@forge/api", {
  defaultExport: { asUser: () => ({ requestJira, requestConfluence, requestTeamworkGraph }) },
  namedExports: { invokeRemote, route: String.raw },
});
const { getGoverningAdrs, getPreflightContract } = await import("../src/mcp/read_tools.js");
const site = "https://demo.atlassian.net";
const input = { issue_key: " pay-2 " };
const issue = { self: site + "/rest/api/3/issue/123", key: "PAY-2", fields: { parent: { key: "PAY-1" } } };
const contract = { issue_key: "PAY-2", contract_id: "abc", created_at: "today", contract_markdown: "# PAY-2\n- [ ] Check" };
const link = url => ({ object: { url } });

beforeEach(() => {
  for (const fn of [invokeRemote, requestJira, requestConfluence]) fn.mock.resetCalls();
  requestJira.mock.mockImplementation(() => Response.json(issue));
  invokeRemote.mock.mockImplementation(() => Response.json(contract));
});

test("gateway issue URLs use Jira's own site for same-origin ADR filtering", async () => {
  requestJira.mock.mockImplementation(path => {
    if (path.endsWith("/serverInfo")) return Response.json({ baseUrl: site });
    if (path.endsWith("/remotelink")) return Response.json([
      link(site + "/wiki/pages/42"), link("https://other.invalid/wiki/pages/43"),
    ]);
    return Response.json({ ...issue, self: "https://api.atlassian.com/ex/jira/cloud/rest/api/3/issue/123" });
  });
  requestConfluence.mock.mockImplementation(path => path.endsWith("/labels")
    ? Response.json({ results: [{ name: "adr" }] })
    : Response.json({ status: "current", id: "42", title: "Local ADR", version: { number: 2 } }));
  assert.match(await getGoverningAdrs(input), /Local ADR/);
  assert.equal(requestConfluence.mock.callCount(), 2);
});

test("reject invalid keys without making requests", async () => {
  for (const fn of [getGoverningAdrs, getPreflightContract]) {
    assert.match(await fn({ issue_key: "../runs" }), /Provide a Jira issue key/);
  }
  assert.equal(requestJira.mock.callCount(), 0);
  assert.equal(invokeRemote.mock.callCount(), 0);
});

test("issue and parent links are deduplicated and filtered by origin, label and visibility", async () => {
  requestJira.mock.mockImplementation(path => {
    if (path.endsWith("PAY-2/remotelink")) return Response.json([
      link(site + "/wiki/spaces/PAYARCH/pages/1/ADR"), link("https://other.invalid/wiki/pages/999"),
    ]);
    if (path.endsWith("PAY-1/remotelink")) return Response.json([1, 2, 3, 4].map(id =>
      link(site + "/wiki/pages/viewpage.action?pageId=" + id)));
    return Response.json(issue);
  });
  requestConfluence.mock.mockImplementation(path => {
    const id = path.split("/")[5];
    if (id === "4") return new Response(null, { status: 403 });
    if (path.includes("/labels")) return Response.json({ results: [{ name: id === "3" ? "draft" : "adr" }] });
    return Response.json({ status: "current", id, title: "ADR-" + id, version: { number: 7 } });
  });
  const result = await getGoverningAdrs(input);
  assert.match(result, /PAY-2 and parent PAY-1/);
  assert.deepEqual(result.match(/ADR-\d+/g), ["ADR-1", "ADR-2"]);
  assert.match(result, /version 7/);
  assert.equal(requestConfluence.mock.callCount(), 7);
});

test("an issue without a parent has no fields in Jira's response", async () => {
  const { fields, ...alone } = issue;
  requestJira.mock.mockImplementation(path => Response.json(path.endsWith("remotelink") ? [link(site + "/wiki/pages/7")] : alone));
  requestConfluence.mock.mockImplementation(path => path.endsWith("/labels")
    ? Response.json({ results: [{ name: "adr" }] })
    : Response.json({ status: "current", id: "7", title: "ADR-7", version: { number: 2 } }));
  assert.match(await getGoverningAdrs(input), /Linked ADRs for PAY-2\n- ADR-7/);
  assert.ok((await getPreflightContract(input)).endsWith(contract.contract_markdown));
});

test("no visible links yields an explicit empty result", async () => {
  requestJira.mock.mockImplementation(path => Response.json(path.endsWith("remotelink") ? [] : issue));
  assert.match(await getGoverningAdrs(input), /No accessible/);
});

test("configured Query 1 uses graph links and still validates ADR visibility", async t => {
  const oldKey = process.env.TWG_ADR_LINKS_QUERY_KEY;
  process.env.TWG_ADR_LINKS_QUERY_KEY = "saved-query";
  t.after(() => {
    if (oldKey === undefined) delete process.env.TWG_ADR_LINKS_QUERY_KEY;
    else process.env.TWG_ADR_LINKS_QUERY_KEY = oldKey;
  });
  requestJira.mock.mockImplementation(path => {
    assert.match(path, /fields=parent/);
    return Response.json({ ...issue, id: "123", fields: {} });
  });
  requestTeamworkGraph.mock.mockImplementation((query, variables) => {
    assert.match(query, /^query SpecFirewall_AdrLinks\(/);
    assert.match(query, /JiraWorkItemRemoteLink/);
    assert.equal(variables.queryKey, "saved-query");
    assert.deepEqual(variables.queryParams, { id: "ari:cloud:jira:cloud:issue/123" });
    return Response.json({ data: { customQuery: { edges: [{ node: { columns: [{
      key: "link", value: { data: { webUrl: site + "/wiki/spaces/PAYARCH/pages/7/ADR" } },
    }] } }] } } });
  });
  requestConfluence.mock.mockImplementation(path => path.endsWith("/labels")
    ? Response.json({ results: [{ name: "adr" }] })
    : Response.json({ status: "current", id: "7", title: "ADR-7", version: { number: 2 } }));
  assert.match(await getGoverningAdrs(input, { cloudId: "cloud" }), /ADR-7/);
  assert.equal(requestJira.mock.callCount(), 1);
});

test("denied issue access prevents contract lookup", async () => {
  requestJira.mock.mockImplementation(() => new Response(null, { status: 403 }));
  assert.match(await getPreflightContract(input), /access/);
  assert.equal(invokeRemote.mock.callCount(), 0);
});

test("contract lookup preserves the checklist and uses a signed read", async () => {
  assert.ok((await getPreflightContract(input)).endsWith(contract.contract_markdown));
  assert.deepEqual(invokeRemote.mock.calls[0].arguments, [
    "specfirewall-backend", { path: "/contract/PAY-2/latest", method: "GET" },
  ]);
});

test("do not return another issue's contract", async () => {
  invokeRemote.mock.mockImplementation(() => Response.json({ ...contract, issue_key: "PAY-3" }));
  assert.match(await getPreflightContract(input), /mismatched/);
});

test("missing contract and unavailable backend are distinct", async () => {
  for (const status of [404, 503]) {
    invokeRemote.mock.mockImplementation(() => new Response(null, { status }));
    assert.match(await getPreflightContract(input), status === 404 ? /No saved contract/ : /503/);
  }
});

test("a missing user consent reaches the platform", async () => {
  requestJira.mock.mockImplementation(() => {
    throw Object.assign(new Error("Authentication Required"), { name: "NEEDS_AUTHENTICATION_ERR" });
  });
  for (const fn of [getGoverningAdrs, getPreflightContract]) {
    await assert.rejects(fn(input), { name: "NEEDS_AUTHENTICATION_ERR" });
  }
});
