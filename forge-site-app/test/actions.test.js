import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";

const invokeRemote = mock.fn();
const requestJira = mock.fn();
mock.module("@forge/api", {
  defaultExport: { asUser: () => ({ requestJira }) },
  namedExports: { invokeRemote, route: (strings, ...values) => String.raw({ raw: strings }, ...values.map(encodeURIComponent)) },
});
const { listBlockedPrs, summarizeAdrCompliance } = await import("../src/agents/rovo_actions.js");
const { preflightCheckPatch, requestAdrWaiver } = await import("../src/mcp/check_waiver_tools.js");

const json = (body, status = 200) => new Response(JSON.stringify(body), { status });
const backendReturns = (...responses) => {
  for (const [index, response] of responses.entries()) invokeRemote.mock.mockImplementationOnce(async () => response, index);
};
const remoteCalls = () => invokeRemote.mock.calls.map(({ arguments: [remote, request] }) => ({ remote, ...request }));
const commentBody = () => JSON.parse(requestJira.mock.calls[0].arguments[1].body).body;

const WAIVER = { issue_key: "PAY-2", run_id: "run-1", adr_page_id: "3112961", reason: "Legacy gateway has no idempotency support." };
const OWNER = { adr_page_id: "3112961", account_id: "712020:owner", display_name: "Priya Shah", team: "Payments" };
const VIOLATION = {
  rule_id: "3112961-T1-R1",
  adr_page_id: "3112961",
  severity: "BLOCK",
  file: "services/payments/typescript/payments.ts",
  line: 8,
  message: "createPayment does not call verifyIdempotencyKey.",
  quote: "Every payment handler must verify the idempotency key before charging.",
};

beforeEach(() => {
  invokeRemote.mock.resetCalls();
  requestJira.mock.resetCalls();
  requestJira.mock.mockImplementation(async () => json({ id: "10001" }, 201));
});

test("list-blocked-prs asks for recent Bitbucket runs and lists each blocked PR", async () => {
  const createdAt = new Date(Date.now() - 3 * 3600_000 - 60_000).toISOString();
  backendReturns(json([{
    run_id: "run-1", source: "bitbucket_pr", pr_id: "12", jira_issue_key: "PAY-2", commit_sha: "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    status: "BLOCKED", tier2_status: "OK", latency_ms: 900, created_at: createdAt, violation_count: 2, blocking_adr_page_ids: ["3112961", "3112962"],
  }]));

  const result = await listBlockedPrs({ limit: 5 });

  assert.deepEqual(remoteCalls(), [{ remote: "specfirewall-backend", path: "/runs?source=bitbucket_pr&limit=100", method: "GET" }]);
  assert.equal(result, "Blocked PRs (1):\n- PR 12 · PAY-2 · commit a1b2c3d4e5f6 · blocking ADR pages 3112961, 3112962 · 3h old");
});

test("list-blocked-prs says when nothing is blocked", async () => {
  backendReturns(json([]));

  assert.equal(await listBlockedPrs({}), "No pull requests are blocked.");
});

test("list-blocked-prs lists each PR once by its latest run and keeps repositories apart", async () => {
  const run = (pr_id, status, sha) => ({
    run_id: `run-${sha}`, source: "bitbucket_pr", pr_id, jira_issue_key: "PAY-2", commit_sha: sha.repeat(40), status,
    tier2_status: "OK", latency_ms: 900, created_at: new Date().toISOString(), violation_count: 1, blocking_adr_page_ids: ["3112961"],
  });
  // Newest first, as GET /runs returns them.
  backendReturns(json([
    run("acme/demo-repo#1", "PASS", "d"),
    run("acme/demo-repo-qa#1", "BLOCKED", "c"),
    run("acme/demo-repo#2", "BLOCKED", "b"),
    run("acme/demo-repo#1", "BLOCKED", "a"),
    run("acme/demo-repo#2", "PASS", "9"),
    run("acme/demo-repo-qa#1", "BLOCKED", "8"),
  ]));

  assert.equal(await listBlockedPrs({}), [
    "Blocked PRs (2):",
    "- PR acme/demo-repo-qa#1 · PAY-2 · commit cccccccccccc · blocking ADR pages 3112961 · 0m old",
    "- PR acme/demo-repo#2 · PAY-2 · commit bbbbbbbbbbbb · blocking ADR pages 3112961 · 0m old",
  ].join("\n"));
});

test("actions return a readable error for a non-200 or an unreachable backend", async () => {
  backendReturns(json({ detail: "route not allowed for this app" }, 403), json({ detail: "llm unavailable" }, 503), json({}, 422));
  invokeRemote.mock.mockImplementationOnce(async () => { throw new Error("socket hang up"); }, 3);

  assert.equal(await listBlockedPrs({}), "Could not list blocked PRs: the SpecFirewall backend returned 403.");
  assert.equal(await summarizeAdrCompliance({}), "Could not summarize ADR compliance: the SpecFirewall backend returned 503.");
  assert.equal(
    await preflightCheckPatch({ issue_key: "PAY-2", unified_diff: "" }),
    "SpecFirewall could not check the patch: the SpecFirewall backend returned 422.",
  );
  assert.equal(await listBlockedPrs({}), "Could not list blocked PRs: the SpecFirewall backend could not be reached.");
});

test("summarize-adr-compliance returns the numbers and a two-line summary", async () => {
  const summary = {
    days: 30, total_runs: 8, by_status: { PASS: 5, BLOCKED: 2, NEEDS_REVIEW: 1, OVERRIDDEN: 0 },
    by_source: { mcp_ide: 3, bitbucket_pr: 5, judge_sim: 0 }, needs_review_rate: 0.125, tier2_unavailable_rate: 0,
    latency_p50_ms: 800, latency_p95_ms: 2100, top_adr_pages: [{ adr_page_id: "3112961", title: "ADR-002", block_findings: 3 }],
    top_rules: [{ rule_id: "3112961-T1-R1", adr_page_id: "3112961", block_findings: 3 }], waiver_count: 1, chain_valid: true,
  };
  backendReturns(json(summary));

  const result = await summarizeAdrCompliance({ days: 30 });

  assert.deepEqual(remoteCalls(), [{ remote: "specfirewall-backend", path: "/compliance/summary?days=30", method: "GET" }]);
  assert.deepEqual(result, {
    ...summary,
    block_rate: 0.25,
    summary: "8 verification runs in the last 30 days, 25% blocked.\nTop ADR: ADR-002 (3 blocking findings). Waiver chain valid: yes.",
  });
});

test("summarize-adr-compliance defaults to 7 days and handles no runs", async () => {
  backendReturns(json({
    days: 7, total_runs: 0, by_status: { PASS: 0, BLOCKED: 0, NEEDS_REVIEW: 0, OVERRIDDEN: 0 }, by_source: {},
    needs_review_rate: 0, tier2_unavailable_rate: 0, latency_p50_ms: null, latency_p95_ms: null,
    top_adr_pages: [], top_rules: [], waiver_count: 0, chain_valid: false,
  }));

  const result = await summarizeAdrCompliance(undefined);

  assert.equal(remoteCalls()[0].path, "/compliance/summary?days=7");
  assert.equal(result.summary, "0 verification runs in the last 7 days, 0% blocked.\nTop ADR: none. Waiver chain valid: no.");
});

test("preflight-check-patch explains a rejected diff", async () => {
  backendReturns(json({ detail: "invalid unified diff: not a unified diff" }, 422));
  assert.equal(await preflightCheckPatch({ issue_key: "PAY-2", unified_diff: "x" }), "SpecFirewall could not check the patch: invalid unified diff: not a unified diff.");
});

test("preflight-check-patch posts the diff as mcp_ide and lists violations with quotes", async () => {
  backendReturns(json({
    run_id: "run-1", status: "BLOCKED", tier2_status: "TIER2_UNAVAILABLE", latency_ms: 700,
    violations: [VIOLATION],
    needs_review: [{ ...VIOLATION, rule_id: "3112961-T2-R1", severity: "WARN", line: 12, message: "Retries are unbounded.", quote: "Retry at most three times.", citation_valid: false }],
  }));

  const result = await preflightCheckPatch({ issue_key: "PAY-2", unified_diff: "--- a/x\n+++ b/x\n" });

  const [call] = remoteCalls();
  assert.equal(call.path, "/verify-diff");
  assert.equal(call.method, "POST");
  assert.deepEqual(JSON.parse(call.body), { issue_key: "PAY-2", source: "mcp_ide", unified_diff: "--- a/x\n+++ b/x\n" });
  assert.equal(result, [
    "SpecFirewall preflight for PAY-2: BLOCKED (run run-1, tier2_status TIER2_UNAVAILABLE)",
    "Violations:",
    '- ADR quote: "Every payment handler must verify the idempotency key before charging."',
    "  - services/payments/typescript/payments.ts:8 BLOCK 3112961-T1-R1: createPayment does not call verifyIdempotencyKey.",
    "Needs review (the ADR citation could not be validated):",
    '- ADR quote: "Retry at most three times."',
    "  - services/payments/typescript/payments.ts:12 WARN 3112961-T2-R1: Retries are unbounded.",
    "Fix the violations above and call preflight-check-patch again before opening a PR.",
  ].join("\n"));
});

test("preflight-check-patch shows each cited ADR sentence once per file with every rule and line", async () => {
  const quote = "The functions createPayment, capturePayment and refundPayment must call verifyIdempotencyKey(request.idempotencyKey) before any call to the payment gateway.";
  const file = "services/payments/typescript/demo.ts";
  backendReturns(json({
    run_id: "run-3", status: "BLOCKED", tier2_status: "OK", latency_ms: 900, needs_review: [],
    violations: [
      { ...VIOLATION, file, line: 1, quote },
      { ...VIOLATION, file, line: 5, rule_id: "3112961-T1-R2", message: "Retries are unbounded.", quote: "Retry at most three times." },
      { ...VIOLATION, file, line: 2, rule_id: "3112961-T2-R1", message: "Calls gateway.charge without calling verifyIdempotencyKey first.", quote: ` ${quote}\n` },
      { ...VIOLATION, file: "services/payments/typescript/refund.ts", line: 3, quote },
    ],
  }));

  assert.equal(await preflightCheckPatch({ issue_key: "PAY-2", unified_diff: "diff" }), [
    "SpecFirewall preflight for PAY-2: BLOCKED (run run-3, tier2_status OK)",
    "Violations:",
    `- ADR quote: "${quote}"`,
    `  - ${file}:1 BLOCK 3112961-T1-R1: createPayment does not call verifyIdempotencyKey.`,
    `  - ${file}:2 BLOCK 3112961-T2-R1: Calls gateway.charge without calling verifyIdempotencyKey first.`,
    '- ADR quote: "Retry at most three times."',
    `  - ${file}:5 BLOCK 3112961-T1-R2: Retries are unbounded.`,
    `- ADR quote: "${quote}"`,
    "  - services/payments/typescript/refund.ts:3 BLOCK 3112961-T1-R1: createPayment does not call verifyIdempotencyKey.",
    "Fix the violations above and call preflight-check-patch again before opening a PR.",
  ].join("\n"));
});

test("preflight-check-patch says a clean patch can go to a PR", async () => {
  backendReturns(json({ run_id: "run-2", status: "PASS", tier2_status: "OK", latency_ms: 500, violations: [], needs_review: [] }));

  assert.equal(
    await preflightCheckPatch({ issue_key: "PAY-2", unified_diff: "diff" }),
    "SpecFirewall preflight for PAY-2: PASS (run run-2, tier2_status OK)\nNo ADR violations found. You can open the PR.",
  );
});

test("request-adr-waiver mentions the ADR owner from the latest contract and never calls /waiver", async () => {
  backendReturns(json({ contract_id: "c-1", owners: [{ ...OWNER, adr_page_id: "999" }, OWNER] }));

  const result = await requestAdrWaiver(WAIVER);

  assert.equal(result, "waiver requested, pending owner approval");
  assert.deepEqual(remoteCalls(), [{ remote: "specfirewall-backend", path: "/contract/PAY-2/latest", method: "GET" }]);
  const [path, init] = requestJira.mock.calls[0].arguments;
  assert.equal(path, "/rest/api/3/issue/PAY-2/comment");
  assert.equal(init.method, "POST");
  assert.deepEqual(commentBody().content, [
    {
      type: "paragraph",
      content: [
        { type: "mention", attrs: { id: "712020:owner", text: "@Priya Shah" } },
        { type: "text", text: " " },
        { type: "text", text: "SpecFirewall waiver requested for ADR page 3112961 on verification run run-1." },
      ],
    },
    { type: "paragraph", content: [{ type: "text", text: "Reason: Legacy gateway has no idempotency support." }] },
    { type: "paragraph", content: [{ type: "text", text: "Nothing is waived yet. The ADR owner approves this in the SpecFirewall issue panel." }] },
  ]);
});

test("request-adr-waiver still comments without a mention when there is no contract", async () => {
  backendReturns(json({ detail: "no contract for issue" }, 404));

  const result = await requestAdrWaiver(WAIVER);

  assert.equal(result, "waiver requested, pending owner approval. The comment mentions no one because no ADR owner was found "
    + "(the SpecFirewall backend returned 404).");
  assert.deepEqual(remoteCalls().map((call) => call.path), ["/contract/PAY-2/latest"]);
  assert.deepEqual(commentBody().content[0].content, [
    { type: "text", text: "SpecFirewall waiver requested for ADR page 3112961 on verification run run-1." },
    { type: "text", text: " No ADR owner was found to mention." },
  ]);
});

test("request-adr-waiver says so when the contract lists no owner for the ADR", async () => {
  backendReturns(json({ contract_id: "c-1", owners: [{ ...OWNER, adr_page_id: "999" }] }));

  const result = await requestAdrWaiver(WAIVER);

  assert.match(result, /the latest contract for PAY-2 lists no owner for ADR page 3112961/);
  assert.equal(commentBody().content[0].content.length, 2);
  assert.deepEqual(remoteCalls().map((call) => call.path), ["/contract/PAY-2/latest"]);
});

test("request-adr-waiver returns a readable error when Jira rejects the comment", async () => {
  backendReturns(json({ contract_id: "c-1", owners: [OWNER] }));
  requestJira.mock.mockImplementation(async () => json({ errorMessages: ["Issue does not exist"] }, 404));

  assert.equal(await requestAdrWaiver(WAIVER), "Could not request the waiver: Jira returned 404 for the comment on PAY-2.");
});
