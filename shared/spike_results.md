# Day 1 risk spikes

Record the observed result, date, and evidence link for each check. Do not mark a capability as available based only on an assumption.

| Check | Owner | Result | Evidence / fallback |
| --- | --- | --- | --- |
| Rovo enabled on developer site | Sahil | Not checked | If unavailable, build the Rovo agent last. |
| TWG Labs Query Builder returns rows for a persisted test query | Anurag | Not checked | Fall back to Jira and Confluence REST link lookups. |
| `rovo:agentConnector` deploys and agent is assignable | Anurag | Not checked | Use `rovo:agent` plus a Jira trigger; drop streaming. |
| `rovo:mcp` deploys and appears under Connected apps | Sahil | Not checked | Expose tools through a Forge web trigger for the demo. |
| `bitbucket:mergeCheck` appears in repository settings | Anurag | Not checked | Use a PR trigger plus build status as the gate. |
| Forge Remote reaches a hello-world backend | Sahil | Not checked | Resolve this before building integrations. |

