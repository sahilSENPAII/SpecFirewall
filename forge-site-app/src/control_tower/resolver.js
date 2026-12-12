/** Control Tower resolvers: compliance overview and the Judge Simulator check. */

import { makeResolver } from "@forge/resolver";
import { callBackend } from "../backend.js";

export const handler = makeResolver({
  async getOverview({ payload }) {
    const [summary, blocked, recent] = await Promise.all([
      callBackend(`/compliance/summary?${new URLSearchParams({ days: payload.days })}`),
      callBackend(`/runs?${new URLSearchParams({ status: "BLOCKED", source: "bitbucket_pr", limit: 20 })}`),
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
