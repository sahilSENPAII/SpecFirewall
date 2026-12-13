# Release QA pass A

Use the demo site and synthetic fixture. Each live check starts pending and needs an observed result before recording.

| Step | Action | Expected evidence |
| --- | --- | --- |
| 1 | Confirm the intended personal Forge installations and open the Jira panel | Jira and Confluence report the deployed major version, and the panel renders |
| 2 | Edit an ADR in PAYARCH and check compilation before generating a fresh contract for PAY-2 | The new compilation and contract reference the expected page version and exact rule quote |
| 3 | Assign a disposable Jira work item to the contract agent, then open its panel | The agent returns a contract and the corresponding saved snapshot appears on the issue |
| 4 | Push a violating commit to a disposable demo PR and exercise the Required merge check | The verdict for that SHA is BLOCKED and Bitbucket refuses the merge |
| 5 | Attempt a waiver with a non-owner account without admin rights, then approve with the ADR owner or a Jira admin | The first request is denied. The authorized approval records the intended ADR and approver |
| 6 | Repeat the Required check on the same SHA once all blocking findings are waived | The run is OVERRIDDEN, merge is allowed, and Control Tower reports a valid audit chain |
| 7 | Push a corrected commit and rerun the check | The new SHA receives its own verdict and the prior SHA retains its history |

## Setup dependencies

- An Atlassian administrator must approve the 4.0.0 scope upgrade for the Jira and Confluence installations in anurag-dev.
- Register the saved links and owners queries and configure `TWG_ADR_LINKS_QUERY_KEY` and `TWG_ADR_OWNERS_QUERY_KEY` on anurag-dev. Redeploy after setting the variables. See [Teamwork Graph setup](teamwork_graph.md).
- Set `A2A_JIRA_SITE=one-atlas-zhii.atlassian.net` on Render. Keep the existing site app route scopes and add `/a2a/json-rpc`, `/contract`, `/verdict/{commit_sha}`, and `/waiver`. The release needs the backend revision containing the A2A endpoint. Verify the deployed commit before assigning the test issue. See [API contracts](api_contracts.md).
- Use a disposable PR and keep the waiver reason clearly labeled as a demo. The waiver creates a permanent audit entry. Record the issue key, SHA, run ID and observed statuses. Keep credentials out of the handoff.
