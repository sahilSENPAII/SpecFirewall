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
const { postVerificationComment } = await import("../src/bitbucket/pr_comment_trigger.js");

const source = "a".repeat(40);
const event = { workspace: { uuid: "{w}" }, repository: { uuid: "{r}" }, pullrequest: { id: 7 } };
const runId = "11111111-1111-4111-8111-111111111111";
const blockFinding = {
  rule_id: "3112961-T1-R1", adr_page_id: "3112961", severity: "BLOCK", file: "services/checkout/app.py", line: 12,
  message: "Checkout imports payments.ledger.", quote: "Checkout must not | import the ledger.",
};
const reviewFinding = {
  rule_id: "4096001-T2-R1", adr_page_id: "4096001", severity: "BLOCK", file: "api.ts", line: 3,
  message: "Unverified citation.", quote: "Invented text.", citation_valid: false,
};
const owners = [{ adr_page_id: "3112961", account_id: "557058:owner", display_name: "Ada", team: "Payments" }];
let comments;

beforeEach(() => {
  kvs.clear();
  comments = [];
  process.env.JIRA_SITE = "example.atlassian.net";
  requestBitbucket.mock.mockImplementation(({ value }, options) => {
    if (value.endsWith("/pullrequests/7")) {
      return Response.json({ title: "PAY-2 checkout", source: { commit: { hash: source.slice(0, 12) } } });
    }
    if (value.includes("/commit/")) return Response.json({ hash: source });
    comments.push({ path: value, method: options.method, raw: JSON.parse(options.body).content.raw });
    return Response.json({ id: 99 }, { status: options.method === "POST" ? 201 : 200 });
  });
});

function backend(verdict, contract = { owners }) {
  invokeRemote.mock.mockImplementation((_, { path }) => {
    if (path.startsWith("/verdict/")) return typeof verdict === "number" ? new Response(null, { status: verdict }) : Response.json(verdict);
    return typeof contract === "number" ? new Response(null, { status: contract }) : Response.json(contract);
  });
}

test("BLOCKED lists citations, needs review items, the owner mention and the waiver link", async () => {
  backend({ run_id: runId, status: "BLOCKED", violations: [blockFinding, reviewFinding] });
  await postVerificationComment(event);
  const [{ path, method, raw }] = comments;
  assert.equal(method, "POST");
  assert.equal(path, "/2.0/repositories/{w}/{r}/pullrequests/7/comments");
  assert.equal(invokeRemote.mock.calls.at(-2).arguments[1].path, `/verdict/${source}`);
  assert.match(raw, /\*\*Verdict: BLOCKED\*\* for commit `aaaaaaaaaaaa`/);
  assert.match(raw, /\| "Checkout must not \\\| import the ledger." \| `services\/checkout\/app.py:12` \| 3112961-T1-R1 \| Checkout imports payments.ledger. \|/);
  assert.match(raw, /#### Needs review[\s\S]*\| `api.ts:3` \| 4096001-T2-R1 \|/);
  assert.match(raw, /- ADR page 3112961: @\{557058:owner\}/);
  assert.match(raw, /- ADR page 4096001: owner not listed/);
  assert.match(raw, /\[PAY-2\]\(https:\/\/example.atlassian.net\/browse\/PAY-2\)/);
  assert.equal(kvs.get("pr-comment:r:7"), 99);
});

test("each cited ADR sentence shows once per file above every rule and line that cites it", async () => {
  const again = { ...blockFinding, rule_id: "3112961-T2-R1", line: 14, message: "Ledger is imported again.", quote: ` ${blockFinding.quote}\n` };
  const other = { ...blockFinding, rule_id: "3112961-T1-R2", line: 20, message: "Checkout writes the ledger.", quote: "Checkout must not write ledger rows." };
  const worker = { ...blockFinding, file: "services/checkout/worker.py", line: 3 };
  backend({ run_id: runId, status: "BLOCKED", violations: [blockFinding, other, worker, again] });
  await postVerificationComment(event);
  const rows = comments[0].raw.split("\n").filter((line) => line.startsWith("| ") && !line.startsWith("| ADR quote"));
  assert.deepEqual(rows, [
    '| "Checkout must not \\| import the ledger." | `services/checkout/app.py:12` | 3112961-T1-R1 | Checkout imports payments.ledger. |',
    "|  | `services/checkout/app.py:14` | 3112961-T2-R1 | Ledger is imported again. |",
    '| "Checkout must not write ledger rows." | `services/checkout/app.py:20` | 3112961-T1-R2 | Checkout writes the ledger. |',
    '| "Checkout must not \\| import the ledger." | `services/checkout/worker.py:3` | 3112961-T1-R1 | Checkout imports payments.ledger. |',
  ]);
});

test("NEEDS_REVIEW shows only the needs review section", async () => {
  backend({ run_id: runId, status: "NEEDS_REVIEW", violations: [reviewFinding] });
  await postVerificationComment(event);
  const { raw } = comments[0];
  assert.match(raw, /\*\*Verdict: NEEDS_REVIEW\*\*/);
  assert.match(raw, /#### Needs review/);
  assert.equal(raw.match(/\| Location \|/g).length, 1);
  assert.match(raw, /#### ADR owners/);
});

test("PASS skips owners and waivers", async () => {
  backend({ run_id: runId, status: "PASS", violations: [] });
  await postVerificationComment(event);
  const { raw } = comments[0];
  assert.match(raw, /\*\*Verdict: PASS\*\* for commit `aaaaaaaaaaaa`\. Verification passed\./);
  assert.doesNotMatch(raw, /\| Location|ADR owners|waiver/);
  assert.equal(invokeRemote.mock.calls.at(-1).arguments[1].path, `/verdict/${source}`);
});

test("a missing contract or owner leaves owners unlisted without a mention", async () => {
  backend({ run_id: runId, status: "BLOCKED", violations: [blockFinding] }, 404);
  await postVerificationComment(event);
  backend({ run_id: runId, status: "BLOCKED", violations: [blockFinding] }, { owners: [] });
  await postVerificationComment(event);
  for (const { raw } of comments) {
    assert.match(raw, /- ADR page 3112961: owner not listed/);
    assert.doesNotMatch(raw, /@\{/);
  }
});

test("a second run updates the saved comment instead of posting again", async () => {
  backend({ run_id: runId, status: "BLOCKED", violations: [blockFinding] });
  await postVerificationComment(event);
  backend({ run_id: runId, status: "PASS", violations: [] });
  await postVerificationComment(event);
  assert.deepEqual(comments.map(({ method }) => method), ["POST", "PUT"]);
  assert.equal(comments[1].path, "/2.0/repositories/{w}/{r}/pullrequests/7/comments/99");
  assert.match(comments[1].raw, /Verdict: PASS/);
});

test("a missing verdict posts a pending note and backend errors do not throw", async () => {
  backend(404);
  await postVerificationComment(event);
  assert.match(comments[0].raw, /Verification pending for commit `aaaaaaaaaaaa`/);

  backend(503);
  await postVerificationComment(event);
  invokeRemote.mock.mockImplementation(() => { throw new Error("ECONNRESET"); });
  await postVerificationComment(event);
  assert.deepEqual(comments.map(({ method }) => method), ["POST", "PUT", "PUT"]);
  for (const { raw } of comments.slice(1)) assert.match(raw, /could not read the verdict for commit `aaaaaaaaaaaa`/);

  requestBitbucket.mock.mockImplementation(() => { throw new Error("Bitbucket down"); });
  const error = mock.method(console, "error", () => {});
  await assert.doesNotReject(postVerificationComment(event));
  assert.equal(error.mock.callCount(), 1);
  error.mock.restore();
});

test("events caused by the app itself are ignored", async () => {
  backend({ run_id: runId, status: "PASS", violations: [] });
  await postVerificationComment({ ...event, selfGenerated: true });
  assert.equal(comments.length, 0);
});
