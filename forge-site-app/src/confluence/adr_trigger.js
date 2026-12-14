import api, { invokeRemote, route } from "@forge/api";
import { InvocationError, InvocationErrorCode } from "@forge/events";

const labelAdded = "avi:confluence:added:label";
const textBlocks = new Set(["paragraph", "heading", "codeBlock", "tableCell", "tableHeader"]);

export async function onPageEvent(event) {
  const content = event?.content;
  if (event?.selfGenerated || content?.type !== "page" || content.status !== "current" || content.subType === "live") return;
  if (event.eventType === labelAdded && event.label?.name !== "adr") return;
  if (typeof content.id === "number" && !Number.isSafeInteger(content.id)) return;
  const pageId = String(content.id ?? "");
  if (!/^\d+$/.test(pageId)) return;

  // Compare this wall-clock sample with the published version's timestamp.
  // Separate API reads from the remote call without logging the page body.
  const startedAt = Date.now();
  try {
    if (!(await hasAdrLabel(pageId))) return;
    const labelsAt = Date.now();

    const response = await api.asApp().requestConfluence(
      route`/wiki/api/v2/pages/${pageId}?body-format=atlas_doc_format`,
    );
    const page = await readConfluence(response, "page lookup");
    if (!page || page.status !== "current") return;
    const pageAt = Date.now();

    const version = page.version?.number;
    if (!Number.isSafeInteger(version) || version < 1 || typeof page.title !== "string"
      || !page.title.trim() || typeof page.ownerId !== "string" || !page.ownerId.trim()) {
      throw new Error("Confluence returned incomplete ADR page metadata");
    }
    const eventVersion = content.version?.number;
    if (Number.isSafeInteger(eventVersion) && version < eventVersion) {
      throw new RetryableError("Confluence has not surfaced the updated page version yet");
    }

    const payload = {
      page_id: pageId,
      version,
      title: page.title,
      body_text: documentText(page.body?.atlas_doc_format?.value),
      owner_account_id: page.ownerId,
    };
    const remoteAt = Date.now();
    const compiled = await invokeRemote("specfirewall-backend", {
      path: "/compile-adr",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!compiled.ok) throw responseError("ADR compilation", compiled.status);
    const finishedAt = Date.now();
    console.log(`SpecFirewall compiled or reused ADR page=${pageId} version=${version}`
      + ` startedAt=${new Date(startedAt).toISOString()} labelsMs=${labelsAt - startedAt}`
      + ` pageMs=${pageAt - labelsAt} prepareMs=${remoteAt - pageAt}`
      + ` remoteMs=${finishedAt - remoteAt} totalMs=${finishedAt - startedAt}`);
  } catch (error) {
    if (error instanceof RetryableError) {
      console.warn(`SpecFirewall will retry ADR page=${pageId}: ${error.message}`);
      return new InvocationError({ retryAfter: 30, retryReason: InvocationErrorCode.FUNCTION_RETRY_REQUEST });
    }
    throw error;
  }
}

export async function hasAdrLabel(pageId, client = api.asApp()) {
  const cursors = new Set();
  let cursor = "";
  do {
    const response = await client.requestConfluence(
      cursor ? route`/wiki/api/v2/pages/${pageId}/labels?cursor=${cursor}` : route`/wiki/api/v2/pages/${pageId}/labels`,
    );
    const labels = await readConfluence(response, "label lookup");
    if (!labels) return false;
    if (!Array.isArray(labels.results)) throw new Error("Confluence returned an invalid label list");
    if (labels.results.some((label) => label?.name === "adr")) return true;

    const nextLink = labels._links?.next ?? response.headers.get("link")?.match(/<([^>]+)>\s*;\s*rel="?next"?/i)?.[1];
    if (!nextLink) return false;
    cursor = new URL(nextLink, "https://example.invalid").searchParams.get("cursor");
    if (!cursor || cursors.has(cursor)) throw new Error("Confluence returned invalid label pagination");
    cursors.add(cursor);
  } while (cursor);
  return false;
}

async function readConfluence(response, operation) {
  if (response.status === 404) return null;
  if (!response.ok) throw responseError(`Confluence ${operation}`, response.status);
  return response.json();
}

function documentText(value) {
  const doc = typeof value === "string" ? JSON.parse(value) : value;
  if (doc?.type !== "doc" || !Array.isArray(doc.content)) throw new Error("Confluence returned an invalid ADR body");
  return doc.content.map(nodeText).join("").trim();
}

function nodeText(node) {
  if (node?.type === "text") return node.text ?? "";
  if (node?.type === "hardBreak") return "\n";
  const children = Array.isArray(node?.content) ? node.content.map(nodeText).join("") : "";
  return textBlocks.has(node?.type) ? `${children}\n` : children;
}

class RetryableError extends Error {}

function responseError(operation, status) {
  const message = `${operation} returned ${status}`;
  return status === 429 || (status >= 500 && status < 600) ? new RetryableError(message) : new Error(message);
}
