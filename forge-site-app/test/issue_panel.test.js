import assert from "node:assert/strict";
import { mock, test } from "node:test";

const key = "PAY-2";
const context = { accountId: "user", extension: { issue: { key } }, cloudId: "cloud" };
const payload = { runId: "run", pageId: "42", reason: " demo " };
const run = { run_id: "run", jira_issue_key: key, source: "bitbucket_pr", commit_sha: "a".repeat(40) };
const verdict = { run_id: "run", status: "BLOCKED", violations: [{ adr_page_id: "42", severity: "BLOCK" }] };
const writes = [];
const contracts = [];
let current, owner, admin, result;
const client = {
  requestJira: path => Response.json(path.includes("mypermissions")
    ? { permissions: { ADMINISTER: { havePermission: admin } } } : { key, fields: {} }),
  requestConfluence: () => Response.json({ ownerId: owner }),
};
mock.module("@forge/resolver", { namedExports: { makeResolver: handlers => handlers } });
mock.module("@forge/api", {
  defaultExport: { asUser: () => client },
  namedExports: {
    route: String.raw,
    invokeRemote: async (_, { path, body }) => {
      if (path.startsWith("/runs?")) return Response.json([current]);
      if (path === "/verdict/" + run.commit_sha) return Response.json(result);
      if (path === "/waiver") writes.push(JSON.parse(body));
      if (path === "/contract") contracts.push(JSON.parse(body));
      return Response.json({ status: "OVERRIDDEN" });
    },
  },
});
const { handler } = await import("../src/issue_panel/resolver.js");
test("owner ARI errors preserve the previous contract and a successful retry writes once", async t => {
  const site = "https://demo.atlassian.net";
  process.env.TWG_ADR_OWNERS_QUERY_KEY = "owner-query";
  t.after(() => { delete process.env.TWG_ADR_OWNERS_QUERY_KEY; });
  t.mock.method(client, "requestJira", path => path.endsWith("/remotelink")
    ? Response.json([{ object: { url: site + "/wiki/pages/42" } }])
    : Response.json({ key, fields: {}, self: site + "/rest/api/3/issue/123" }));
  t.mock.method(client, "requestConfluence", path => path.endsWith("/labels")
    ? Response.json({ results: [{ name: "adr" }] })
    : Response.json({ id: "42", status: "current", version: { number: 2 }, title: "ADR" }));
  t.after(() => { delete client.requestTeamworkGraph; });
  client.requestTeamworkGraph = () => Response.json({
    errors: [{ message: "Value annotated with @ARI did not contain valid ARI: private-id" }],
  });
  const failure = await handler.generateContract({ context });
  assert.match(failure.error, /identifier during ADR owner lookup/);
  assert.doesNotMatch(failure.error, /private-id/);
  assert.equal(contracts.length, 0);
  client.requestTeamworkGraph = () => Response.json({ data: { customQuery: { edges: [
    { node: { columns: [{ key: "owner", value: { data: { accountId: "user", name: "Owner" } } }] } },
  ] } } });
  await handler.generateContract({ context });
  assert.equal(contracts.length, 1);
  assert.equal(contracts[0].owner_map["42"].account_id, "user");
});
test("missing owner configuration stops contract writes", async () => {
  delete process.env.TWG_ADR_OWNERS_QUERY_KEY;
  assert.match((await handler.generateContract({ context })).error, /not configured/);
});
test("waivers reject unrelated, simulated, truncated or stale runs and non-owners", async () => {
  owner = "user";
  result = verdict;
  for (const changes of [{ jira_issue_key: "PAY-3" }, { source: "judge_sim" }, { commit_sha: "abc" }]) {
    current = { ...run, ...changes };
    assert.ok((await handler.approve({ context, payload })).error);
  }
  current = run;
  result = { ...verdict, run_id: "later" };
  assert.ok((await handler.approve({ context, payload })).error);
  result = verdict;
  owner = "other";
  admin = false;
  assert.match((await handler.approve({ context, payload })).error, /Only the ADR owner/);
  assert.equal(writes.length, 0);
});
test("owner and administrator writes use authenticated identity", async () => {
  current = run;
  result = verdict;
  for (const isAdmin of [false, true]) {
    owner = isAdmin ? "other" : "user";
    admin = isAdmin;
    const response = await handler.approve({ context, payload: { ...payload, approver_account_id: "other" } });
    assert.equal(response.data.status, "OVERRIDDEN");
    assert.deepEqual(writes.at(-1), { run_id: "run", adr_page_id: "42", reason: "demo", approver_account_id: "user" });
  }
});
