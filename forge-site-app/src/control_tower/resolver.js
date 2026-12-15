/** Control Tower resolvers: compliance overview and the Judge Simulator check. */

import { makeResolver } from "@forge/resolver";
import { blockedPrRuns, callBackend } from "../backend.js";

export const handler = makeResolver({
  async getOverview({ payload }) {
    const [summary, blocked, recent] = await Promise.all([
      callBackend(`/compliance/summary?${new URLSearchParams({ days: payload.days })}`),
      blockedPrRuns(),
      callBackend("/runs?limit=20"),
    ]);
    return { summary, blocked, recent };
  },
  runCheck({ payload }) {
    return callBackend("/verify-diff", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ issue_key: payload.issueKey, source: "judge_sim", unified_diff: payload.diff }),
    });
  },
});
