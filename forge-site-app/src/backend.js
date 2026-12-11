/** Call the SpecFirewall backend through the Forge remote, returning a readable error instead of throwing. */

import { invokeRemote } from "@forge/api";

export async function callBackend(path, init = { method: "GET" }) {
  let response;
  try {
    response = await invokeRemote("specfirewall-backend", { path, ...init });
  } catch {
    return { error: "the SpecFirewall backend could not be reached" };
  }
  if (response.status !== 200) return { error: `the SpecFirewall backend returned ${response.status}` };
  return { data: await response.json() };
}
