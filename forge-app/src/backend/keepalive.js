/** Scheduled GET /health through Forge Remote, keeping the Render backend awake. */

import { invokeRemote } from "@forge/api";

export async function run() {
  const start = Date.now();
  try {
    const response = await invokeRemote("specfirewall-backend", { path: "/health", method: "GET" });
    console.log(`backend keepalive status=${response.status} latency_ms=${Date.now() - start}`);
  } catch (error) {
    console.error(`backend keepalive error=${error.message} latency_ms=${Date.now() - start}`);
  }
}
