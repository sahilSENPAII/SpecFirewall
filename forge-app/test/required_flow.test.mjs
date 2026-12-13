import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { route } from "@forge/api";

const requestBitbucket = mock.fn();
const invokeRemote = mock.fn();
mock.module("@forge/api", {
  defaultExport: { asApp: () => ({ requestBitbucket }) },
  namedExports: { route, invokeRemote },
});
mock.module("@forge/kvs", { namedExports: { kvs: new Map() } });
const { onCodePushed, onMerge } = await import("../src/bitbucket/merge_check.js");

test("Required follows the current PR, waiver and corrected commit independently", async () => {
  const event = { workspace: { uuid: "w" }, repository: { uuid: "r" }, pullrequest: { id: 1 } };
  const pr = {
    title: "PAY-2", source: { commit: { hash: "a".repeat(40) } },
    destination: { commit: { hash: "b".repeat(40) } },
  };
  const verdict = {
    run_id: "11111111-1111-4111-8111-111111111111", status: "BLOCKED",
    violations: [{ severity: "BLOCK", rule_id: "3112961-T1-R1", adr_page_id: "3112961",
      file: "payments.ts", line: 11, quote: "Check the idempotency key.", citation_valid: true }],
  };
  requestBitbucket.mock.mockImplementation(({ value }) => {
    if (value.endsWith("/pullrequests/1")) return Response.json(pr);
    if (value.includes("/comments")) return Response.json({ id: 9 });
    return new Response("+charge()");
  });
  invokeRemote.mock.mockImplementation(() => Response.json(verdict));
  assert.equal((await onCodePushed(event)).success, false);
  const blocked = await onMerge(event);
  assert.equal(blocked.success, false);
  assert.match(blocked.message, /3112961-T1-R1.*payments.ts:11.*Check the idempotency key/);
  verdict.status = "NEEDS_REVIEW";
  assert.equal((await onMerge(event)).success, false);
  verdict.status = "OVERRIDDEN";
  assert.equal((await onMerge(event)).success, true);
  pr.source.commit.hash = "c".repeat(40);
  assert.equal((await onMerge(event)).success, false);
  verdict.status = "PASS";
  verdict.violations = [];
  verdict.run_id = "22222222-2222-4222-8222-222222222222";
  assert.equal((await onCodePushed(event)).success, true);
  assert.equal((await onMerge(event)).success, true);
  pr.destination.commit.hash = "d".repeat(40);
  assert.equal((await onMerge(event)).success, false);
});
