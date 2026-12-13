# SpecFirewall Marketplace draft

**Tagline**
Check proposed code changes against your architecture decisions before merge.

**Overview**
SpecFirewall turns Confluence architecture decision records into rules a team can review and enforce. Start with a Jira work item, review its linked ADRs, and generate a contract that preserves the applicable rule versions. Check a patch through the IDE or use Bitbucket merge checks to stop a violating commit. Findings cite the rule, source quote and diff location so a reviewer can see what needs to change.

**Listing highlights**

- Review the applicable decisions before writing or merging code.
- Trace a blocked change to its exact ADR quote and diff line.
- Approve exceptions in Jira and review them in a hash-chained audit log.

**Screenshot capture list**
Capture the Jira contract inside PAY-2, the Bitbucket Required check showing a cited finding, and the Control Tower compliance overview. Use synthetic demo data. Capture after the release QA run.

## Data and egress review for the app owner

| Destination | Purpose and data to review |
| --- | --- |
| Atlassian product APIs | Jira issue and link metadata, Confluence ADR content and page metadata, Teamwork Graph link and ownership results, and Bitbucket commits, diffs and checks |
| SpecFirewall backend on Render | Verification and contract requests travel through Forge Remote |
| PostgreSQL on Neon | Compiled rules, contract snapshots, verification runs, findings and waiver decisions |
| Groq and Gemini | Model requests may contain ADR text or diff excerpts and rules used for semantic evaluation |

Before submission, the app owner needs to supply the final icon and screenshots, approve the privacy and terms URLs, confirm provider retention and handling, and reconcile the listing data disclosures with the final deployment.
