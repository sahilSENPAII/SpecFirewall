# Forge app

The manifest uses the registered SpecFirewall app ID. Use a personal Forge environment for development installs and testing.

## Source map

- `src/backend/`: scheduled backend keepalive through Forge Remote
- `src/twg/`: linked ADR query stub; the Teamwork Graph client and owner query are in `forge-site-app/src/twg/`
- `src/mcp/`: read-only contract tools
- `src/bitbucket/`: cached merge check and pull-request comment trigger
- `src/agents/`: Jira agent bridge
- `src/frontend/`: Jira issue panel

## Bitbucket verification

Use a disposable PR in a Bitbucket workspace where the app is installed. Add that installation's ARI to Render's `FORGE_INSTALLATION_IDS` before calling the backend. Put one Jira issue key in the PR title or source branch, such as `PAY-2`. Enable **SpecFirewall push verification** as informational and **SpecFirewall verdict** as Required on the sandbox target branch. Push a commit to compute the verdict, then attempt the merge. If the destination commit or issue key changes, rerun the push check so the verdict uses the current PR context.

The push check compares the exact source and destination commits, sends the diff to `/verify-diff`, and stores the resulting run's PR context in Forge KVS. At merge time the app reads `/verdict/{commit_sha}` and requires its run to match that context. A waiver can update that same run without recomputing the diff. Verify known pass, block, and override cases in the sandbox before enabling enforcement on the demo repo.

### Emergency override

The normal behavior blocks merge attempts during a backend outage. An operator who needs the emergency override sets `FAIL_OPEN=true`, `FAIL_OPEN_CHANGED_BY` to their operator identifier, and `FAIL_OPEN_CHANGED_AT` to the current ISO 8601 timestamp, then redeploys that Forge environment. To turn it off, set `FAIL_OPEN=false`, update the actor and timestamp, and redeploy again.

Forge records each explicit configuration change in KVS and logs. The hourly audit records it even without a merge attempt. For an outage allow, the merge handler records the enabled configuration and the individual allow in KVS and logs before returning success. Missing audit metadata or an unsuccessful audit write keeps the check closed. A rejected token, a missing verdict, a blocked verdict that the backend returns, and an invalid response cannot use the override. During an outage the app cannot read earlier verdicts, so the override also allows a pull request that was blocked before. Check its SpecFirewall comment before merging.

