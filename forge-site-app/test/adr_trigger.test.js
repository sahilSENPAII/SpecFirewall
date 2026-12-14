import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";
import { route } from "@forge/api";

const requestConfluence = mock.fn();
const invokeRemote = mock.fn();
mock.module("@forge/api", {
  defaultExport: { asApp: () => ({ requestConfluence }) },
  namedExports: { route, invokeRemote },
});
const { onPageEvent } = await import("../src/confluence/adr_trigger.js");

const event = {
  eventType: "avi:confluence:updated:page",
  content: { id: "4096001", type: "page", status: "current", version: { number: 7 } },
};
const labels = { results: [{ name: "adr" }] };
const page = {
  title: "Private title", status: "current", ownerId: "private-owner", version: { number: 7 },
  body: { atlas_doc_format: { value: { type: "doc", content: [{ type: "text", text: "Private body" }] } } },
};

beforeEach(() => {
  requestConfluence.mock.resetCalls();
  invokeRemote.mock.resetCalls();
  invokeRemote.mock.mockImplementation(() => Response.json({ status: "compiled" }));
});

test("records label, page and remote times without page content or identity", async t => {
  let time = Date.UTC(2026, 11, 15);
  t.mock.method(Date, "now", () => time);
  const log = t.mock.method(console, "log", () => {});
  const steps = [[10, labels], [20, page]];
  requestConfluence.mock.mockImplementation(() => {
    const [elapsed, data] = steps.shift();
    time += elapsed;
    return Response.json(data);
  });
  invokeRemote.mock.mockImplementation((remote, options) => {
    assert.equal(options.path, "/compile-adr");
    assert.equal(JSON.parse(options.body).body_text, "Private body");
    time += 40;
    return Response.json({ status: "cached" });
  });
  await onPageEvent(event);
  assert.equal(log.mock.callCount(), 1);
  assert.equal(log.mock.calls[0].arguments.join(" "),
    "SpecFirewall compiled or reused ADR page=4096001 version=7 startedAt=2026-12-15T00:00:00.000Z"
    + " labelsMs=10 pageMs=20 prepareMs=0 remoteMs=40 totalMs=70");
});

test("unlabelled pages do not fetch body, compile or report success", async t => {
  const log = t.mock.method(console, "log", () => {});
  requestConfluence.mock.mockImplementation(() => Response.json({ results: [] }));
  await onPageEvent(event);
  assert.equal(requestConfluence.mock.callCount(), 1);
  assert.equal(invokeRemote.mock.callCount(), 0);
  assert.equal(log.mock.callCount(), 0);
});

test("a stale page requests a retry without a false success timing", async t => {
  const log = t.mock.method(console, "log", () => {});
  t.mock.method(console, "warn", () => {});
  const replies = [labels, { ...page, version: { number: 6 } }];
  requestConfluence.mock.mockImplementation(() => Response.json(replies.shift()));
  assert.ok(await onPageEvent(event));
  assert.equal(invokeRemote.mock.callCount(), 0);
  assert.equal(log.mock.callCount(), 0);
});
