# Day 1 risk spikes

Record the observed result, date, and evidence link for each check. Do not mark a capability as available based only on an assumption.

| Check | Owner | Result | Evidence / fallback |
| --- | --- | --- | --- |
| Rovo enabled on developer site | Sahil | Not usable on specfirewall-dev (Rovo listed Free, but Agents page has no site and no Chat UI). Works on Forge demo site one-atlas-zhii: rovo-spike agent listed under AI and Rovo > Agents (2026-12-06). | Evidence: https://admin.atlassian.com/o/badf5367-a16d-4e99-839e-2bf6c4e925f1/agents (rovo-spike listed, site one-atlas-zhii). Fallback: Use one-atlas-zhii.atlassian.net as the main build and demo site; specfirewall-dev kept as backup. |
| TWG Labs Query Builder returns rows for a persisted test query | Anurag | Partial (2026-12-06 IST). Query Builder returned 1 row for `MATCH (item:JiraWorkItem) RETURN 1 AS found LIMIT 1` on `one-atlas-zhii`. Saving was blocked: the Forge app selector showed “No Forge apps available”. | [Query Builder](https://teamwork-graph.atlassian.com/query-builder). Retry once the registered Forge app is available to Anurag as a contributor. Then save and execute by query key. Fall back to Jira and Confluence REST link lookups if persisted queries are unavailable once app access is in place. |
| `rovo:agentConnector` deploys and agent is assignable | Anurag | Not checked | Use `rovo:agent` plus a Jira trigger; drop streaming. |
| `rovo:mcp` deploys and appears under Connected apps | Sahil | Not checked | Expose tools through a Forge web trigger for the demo. |
| `bitbucket:mergeCheck` appears in repository settings | Anurag | Not checked | Evidence: the one-atlas-zhii Bitbucket workspace had IP allowlisting from demo provisioning, which Sahil disabled via the admin email on 2026-12-07. The workspace is Premium and Workflow > Custom merge checks is available (not yet enabled). Fallback: Use a PR trigger plus build status as the gate. |
| Forge Remote reaches a hello-world backend | Sahil | Not checked | Resolve this before building integrations. |

## Demo data

- Confluence space `PAYARCH` with ADR-001 to ADR-005, labelled `adr`.
- Jira project `PAY` with epic `PAY-1` and stories `PAY-2`, `PAY-3`, `PAY-4` linked to the ADRs. `PAY-2` replaces the planned `PAY-42`.
- Bitbucket project `Payments` with repo `demo-repo` on `main`.
