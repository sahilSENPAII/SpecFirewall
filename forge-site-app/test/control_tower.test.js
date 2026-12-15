import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { beforeEach, mock, test } from "node:test";

const invokeRemote = mock.fn();
mock.module("@forge/api", { namedExports: { invokeRemote } });
const { handler } = await import("../src/control_tower/resolver.js");
const { examples } = await import("../src/control_tower/examples.js");
const { groupByQuote } = await import("../src/findings.js");

const repoRoot = fileURLToPath(new URL("../../", import.meta.url));
const json = (body, status = 200) => new Response(JSON.stringify(body), { status });
const call = (functionKey, payload) => handler({ call: { functionKey, payload }, context: {} });
const remoteCalls = () => invokeRemote.mock.calls.map(({ arguments: [remote, request] }) => ({ remote, ...request }));
const respondByPath = (responses) => invokeRemote.mock.mockImplementation(async (remote, { path }) => responses[path]);

const SUMMARY = { days: 30, total_runs: 2, by_status: { PASS: 2, BLOCKED: 0, NEEDS_REVIEW: 0, OVERRIDDEN: 0 }, chain_valid: true };
const RUN = { run_id: "run-1", status: "PASS", tier2_status: "OK", latency_ms: 420, violations: [], needs_review: [] };

beforeEach(() => {
  invokeRemote.mock.resetCalls();
});

test("getOverview reads the summary for the window, blocked PRs and recent runs", async () => {
  respondByPath({
    "/compliance/summary?days=30": json(SUMMARY),
    "/runs?source=bitbucket_pr&limit=100": json([{ run_id: "run-3", pr_id: "a/r#1", status: "PASS" }, { run_id: "run-2", pr_id: "a/r#1", status: "BLOCKED" }, { run_id: "run-1", pr_id: "a/r#2", status: "BLOCKED" }]),
    "/runs?limit=20": json([{ run_id: "run-1", status: "PASS" }]),
  });

  const result = await call("getOverview", { days: 30 });

  assert.deepEqual(remoteCalls(), [
    { remote: "specfirewall-backend", path: "/compliance/summary?days=30", method: "GET" },
    { remote: "specfirewall-backend", path: "/runs?source=bitbucket_pr&limit=100", method: "GET" },
    { remote: "specfirewall-backend", path: "/runs?limit=20", method: "GET" },
  ]);
  assert.deepEqual(result, {
    summary: { data: SUMMARY },
    blocked: { data: [{ run_id: "run-1", pr_id: "a/r#2", status: "BLOCKED" }] },
    recent: { data: [{ run_id: "run-1", status: "PASS" }] },
  });
});

test("getOverview reports each failed section on its own", async () => {
  respondByPath({
    "/compliance/summary?days=7": json(SUMMARY),
    "/runs?source=bitbucket_pr&limit=100": json({ detail: "route not allowed for this app" }, 403),
  });
  invokeRemote.mock.mockImplementationOnce(async () => { throw new Error("socket hang up"); }, 2);

  const result = await call("getOverview", { days: 7 });

  assert.deepEqual(result, {
    summary: { data: SUMMARY },
    blocked: { error: "the SpecFirewall backend returned 403" },
    recent: { error: "the SpecFirewall backend could not be reached" },
  });
});

test("runCheck posts the diff to verify-diff as judge_sim", async () => {
  respondByPath({ "/verify-diff": json(RUN) });

  const result = await call("runCheck", { issueKey: "PAY-2", diff: examples[0].diff });

  const [request] = remoteCalls();
  assert.equal(request.path, "/verify-diff");
  assert.equal(request.method, "POST");
  assert.deepEqual(JSON.parse(request.body), { issue_key: "PAY-2", source: "judge_sim", unified_diff: examples[0].diff });
  assert.deepEqual(result, { data: RUN });
});

test("runCheck returns a readable error for a non-200", async () => {
  respondByPath({ "/verify-diff": json({ detail: [{ msg: "Field required" }] }, 422) });

  assert.deepEqual(await call("runCheck", { issueKey: "PAY-2", diff: "" }), { error: "the SpecFirewall backend returned 422" });
});

test("each example diff parses and applies to the demo-repo files", () => {
  const files = Object.fromEntries(examples.map(({ value, diff }) => [
    value,
    execFileSync("git", ["apply", "--check", "--numstat", "--directory=demo-repo", "-"], { cwd: repoRoot, input: diff, encoding: "utf8" })
      .trim().split("\n").map((line) => line.split("\t")[2]),
  ]));

  assert.deepEqual(files, {
    "adr-002": ["demo-repo/services/payments/typescript/payments.ts"],
    "adr-003": ["demo-repo/services/checkout/python/checkout.py"],
    compliant: ["demo-repo/services/payments/typescript/payments.ts", "demo-repo/services/checkout/python/checkout.py"],
  });
});

test("the Judge Simulator shows each cited ADR sentence once per file", () => {
  const quote = "Build SQL only with bound parameters.";
  const finding = (rule_id, file, line, text = quote) => ({ rule_id, file, line, quote: text });
  const first = finding("4096001-T1-R1", "checkout.py", 3);
  const second = finding("4096001-T2-R1", "checkout.py", 4, ` ${quote}\n`);
  const other = finding("4096001-T1-R2", "checkout.py", 5, "Log every query.");
  const elsewhere = finding("4096001-T1-R1", "orders.py", 3);
  const unquoted = [finding("4096001-T2-R2", "checkout.py", 6, ""), finding("4096001-T2-R3", "checkout.py", 7, "")];

  assert.deepEqual(groupByQuote([first, other, second, elsewhere, ...unquoted]), [
    { file: "checkout.py", quote, findings: [first, second] },
    { file: "checkout.py", quote: "Log every query.", findings: [other] },
    { file: "orders.py", quote, findings: [elsewhere] },
    { file: "checkout.py", quote: "", findings: [unquoted[0]] },
    { file: "checkout.py", quote: "", findings: [unquoted[1]] },
  ]);
});
