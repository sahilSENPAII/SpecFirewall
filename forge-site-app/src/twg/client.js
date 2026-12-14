/** Teamwork Graph client: runs a customQuery as the user and follows pagination to the end. */
import api from "@forge/api";
import { setTimeout as sleep } from "node:timers/promises";

export async function requestTeamworkGraph(query, variables) {
  const rows = [];
  let after = null;
  for (let attempt = 1; ;) {
    const response = await api.asUser().requestTeamworkGraph(query, { ...variables, after });
    const body = response.ok ? await response.json() : {};
    const code = body.errors?.[0]?.extensions?.code;
    // Rate limits can also arrive as HTTP 200 with a GraphQL error code.
    const retryable = ["QUERY_NOT_FOUND", "PERMISSION_RATE_LIMITED"].includes(code);
    if ((response.status === 429 || response.status >= 500 || retryable) && attempt < 3) {
      await sleep(100 * 2 ** (attempt++ - 1));
      continue;
    }
    if (!response.ok) throw new Error(`Teamwork Graph request failed with HTTP ${response.status}`);
    if (body.errors?.length) throw new Error(`Teamwork Graph query failed: ${code ?? body.errors[0].message}`);
    const result = body.data?.customQuery;
    for (const { node } of result?.edges ?? []) {
      rows.push(Object.fromEntries(node.columns.map(column => [column.key, column.value])));
    }
    if (!result?.pageInfo?.hasNextPage) return rows;
    after = result.pageInfo.endCursor;
    attempt = 1;
  }
}
