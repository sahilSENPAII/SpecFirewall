# Forge app

This folder reserves the Forge app boundary and module layout. The manifest contains a placeholder app ID and cannot be deployed until `forge create` has supplied an ID and implemented modules have declared their scopes, remotes, and resolvers.

## Source map

- `src/backend/`: scheduled backend keepalive through Forge Remote
- `src/twg/`: linked ADR and owner queries
- `src/mcp/`: read-only contract tools and verification/waiver tools
- `src/bitbucket/`: cached merge check and pull-request comment trigger
- `src/agents/`: Jira agent bridge and Rovo actions
- `src/frontend/`: Jira issue panel and global Control Tower

