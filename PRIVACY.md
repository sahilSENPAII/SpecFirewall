# SpecFirewall privacy policy

SpecFirewall is a hackathon project built for Codegeist 2026. This page describes the data the SpecFirewall Forge apps and their backend handle.

## What the apps read

- Confluence pages labeled as ADRs: title, text, version, page ID and owner.
- Jira issues: issue keys, their parent, and the ADR pages linked to them, through Jira and the Teamwork Graph.
- Bitbucket pull requests: the diff, commit SHA and pull request ID, when a check runs.
- Diffs sent to the `preflight-check-patch` MCP tool or the Judge Simulator.

## What the backend stores

The backend runs on Render and stores data in a Neon Postgres database:

- Compiled ADR rules: page ID, version, title, owner Atlassian account ID, the quoted ADR sentences each rule cites, and a hash of the page text. The full page text is not stored.
- Preflight contracts: the Jira issue key and its parent key, the governing ADRs' page IDs, titles, links and rules, and the ADR owners' Atlassian account IDs, names and teams.
- Verification runs: the issue key, pull request ID, commit SHA, status, and findings (file path, line number, cited ADR sentence and message). Full diffs are not stored.
- Waivers: the ADR page ID, the approver's Atlassian account ID and the reason given.

The Bitbucket app also keeps the pull request details of each check, the IDs of its comments and emergency merge records in Forge app storage, which Atlassian hosts.

Data from every installation is stored in one database and is not separated by site. Do not use SpecFirewall with confidential code or documents.

## Third parties

To compile ADR rules and run semantic checks, the backend sends ADR text and diffs to the Groq and Google Gemini model APIs. Their own terms and privacy policies apply to that processing. Render and Neon host the backend and database.

SpecFirewall does not sell data, show ads or use analytics.

## Retention and contact

Stored data is kept until it is deleted. To ask for deletion or to ask a question, open an issue at https://github.com/sahilSENPAII/SpecFirewall/issues.
