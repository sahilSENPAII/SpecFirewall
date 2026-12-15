// Run with Node 24: node --experimental-test-module-mocks --test test/merge_check.test.mjs
import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { route } from "@forge/api";

const requestBitbucket = mock.fn();
const invokeRemote = mock.fn();
const kvs = new Map();
mock.module("@forge/api", {
  defaultExport: { asApp: () => ({ requestBitbucket }) },
  namedExports: { route, invokeRemote },
});
mock.module("@forge/kvs", { namedExports: { kvs } });
const { onCodePushed, onMerge } = await import("../src/bitbucket/merge_check.js");

test("push and merge use the same full SHA and Forge accepts the diff route", async () => {
  const event = { workspace: { uuid: "w" }, repository: { uuid: "r" }, pullrequest: { id: 2 } };
  const source = "a".repeat(40);
  const target = "b".repeat(40);
  const ref = hash => ({ commit: { hash: hash.slice(0, 12) } });
  const paths = [];
  requestBitbucket.mock.mockImplementation(({ value }) => {
    paths.push(value);
    if (value.endsWith("/pullrequests/2")) {
      const destination = { ...ref(target), repository: { full_name: "acme/demo-repo" } };
      return Response.json({ title: "PAY-2", source: ref(source), destination });
    }
    if (value.includes("/commit/")) return Response.json({ hash: value.endsWith("a") ? source : target });
    if (value.endsWith("/comments")) return Response.json({ id: 7 });
    return new Response("+docs");
  });
  const verdict = { run_id: "11111111-1111-4111-8111-111111111111", status: "PASS", violations: [] };
  invokeRemote.mock.mockImplementation(() => Response.json(verdict));
  invokeRemote.mock.mockImplementationOnce(() => new Response(null, { status: 404 }));
  assert.match((await onMerge(event)).message, /verification pending/);
  assert.equal((await onCodePushed(event)).success, true);
  assert.ok(paths.includes(`/2.0/repositories/w/r/diff/${source}..${target}?topic=true`));
  assert.ok(paths.includes("/2.0/repositories/w/r/pullrequests/2/comments"));
  assert.equal((await onMerge(event)).success, true);
  const [, push, comment, merge] = invokeRemote.mock.calls.map(call => call.arguments[1]);
  assert.equal(comment.path, `/verdict/${source}`);
  assert.equal(JSON.parse(push.body).commit_sha, source);
  assert.equal(JSON.parse(push.body).pr_id, "acme/demo-repo#2");
  assert.equal(merge.path, `/verdict/${source}`);
});

test("a blocked merge shows each cited ADR sentence once per file with every rule and line", async () => {
  const event = { workspace: { uuid: "w" }, repository: { uuid: "r" }, pullrequest: { id: 3 } };
  const pr = { title: "PAY-2", source: { commit: { hash: "a".repeat(40) } }, destination: { commit: { hash: "b".repeat(40) } } };
  const quote = "Check the idempotency key.";
  const finding = { severity: "BLOCK", rule_id: "3112961-T1-R1", adr_page_id: "3112961", file: "demo.ts", line: 1, quote };
  const verdict = {
    run_id: "11111111-1111-4111-8111-111111111111", status: "BLOCKED",
    violations: [
      finding,
      { ...finding, rule_id: "3112961-T1-R2", line: 4, quote: "Retry at most three times." },
      { ...finding, rule_id: "3112961-T2-R1", line: 2, quote: ` ${quote}\n` },
      { ...finding, rule_id: "3112961-T2-R2", line: 6, quote: "", message: "Charges twice." },
    ],
  };
  requestBitbucket.mock.mockImplementation(({ value }) => {
    if (value.endsWith("/pullrequests/3")) return Response.json(pr);
    if (value.includes("/comments")) return Response.json({ id: 9 });
    return new Response("+charge()");
  });
  invokeRemote.mock.mockImplementation(() => Response.json(verdict));
  assert.equal((await onCodePushed(event)).message, [
    "SpecFirewall blocked this merge.",
    "3112961-T1-R1, 3112961-T2-R1, ADR page 3112961 · demo.ts:1, 2 · “Check the idempotency key.”",
    "3112961-T1-R2, ADR page 3112961 · demo.ts:4 · “Retry at most three times.”",
    "3112961-T2-R2, ADR page 3112961 · demo.ts:6 · Charges twice.",
  ].join("\n"));
});
