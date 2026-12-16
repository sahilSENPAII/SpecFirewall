import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";
import { route } from "@forge/api";

const requestBitbucket = mock.fn();
const invokeRemote = mock.fn();
const kvs = new Map();
mock.module("@forge/api", {
  defaultExport: { asApp: () => ({ requestBitbucket }) },
  namedExports: { route, invokeRemote },
});
mock.module("@forge/kvs", { namedExports: { kvs } });
const { onMerge } = await import("../src/bitbucket/merge_check.js");

const event = { workspace: { uuid: "w" }, repository: { uuid: "r" }, pullrequest: { id: 1 } };
const pr = { title: "PAY-2", source: { commit: { hash: "a".repeat(40) } }, destination: { commit: { hash: "b".repeat(40) } } };
const proxyError = status => Object.assign(new Error("proxy"), { name: "PROXY_ERR", status });
const respond = status => () => new Response(null, { status });
const fail = error => () => { throw error; };

beforeEach(() => {
  kvs.clear();
  requestBitbucket.mock.mockImplementation(() => Response.json(pr));
  Object.assign(process.env, { FAIL_OPEN: "true", FAIL_OPEN_CHANGED_BY: "operator", FAIL_OPEN_CHANGED_AT: "2026-12-16T10:00:00Z" });
});

test("FAIL_OPEN allows and records a merge only when the backend is unavailable", async () => {
  const outages = [respond(500), respond(503), fail(proxyError(502)), fail(proxyError(504)),
    fail(new TypeError("fetch failed", { cause: { code: "ECONNREFUSED" } }))];
  for (const outage of outages) {
    kvs.clear();
    invokeRemote.mock.mockImplementation(outage);
    assert.equal((await onMerge(event)).success, true);
    const allow = [...kvs].find(([key]) => key.startsWith("fail-open-allow:"))[1];
    assert.equal(allow.commit, pr.source.commit.hash);
  }
  for (const other of [respond(401), respond(404), respond(429), fail(proxyError(400)), fail(proxyError(407)), fail(new Error("bug"))]) {
    invokeRemote.mock.mockImplementation(other);
    assert.equal((await onMerge(event)).success, false);
  }
});

test("a backend that never answers counts as an outage after 10 seconds", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  invokeRemote.mock.mockImplementation(() => new Promise(() => {}));
  const merge = onMerge(event);
  await new Promise(setImmediate);
  t.mock.timers.tick(10_000);
  assert.equal((await merge).success, true);
});

test("an outage blocks when FAIL_OPEN is off, has no operator, or cannot be recorded", async (t) => {
  invokeRemote.mock.mockImplementation(respond(503));
  process.env.FAIL_OPEN = "false";
  assert.equal((await onMerge(event)).success, false);
  process.env.FAIL_OPEN = "true";
  delete process.env.FAIL_OPEN_CHANGED_BY;
  assert.equal((await onMerge(event)).success, false);
  process.env.FAIL_OPEN_CHANGED_BY = "operator";
  t.mock.method(kvs, "set", () => { throw new Error("storage unavailable"); });
  assert.equal((await onMerge(event)).success, false);
});
