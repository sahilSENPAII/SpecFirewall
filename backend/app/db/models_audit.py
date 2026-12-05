"""Verification-run and tamper-evident waiver-log persistence types."""

from typing import Any, Literal, TypedDict


class VerificationRun(TypedDict):
    run_id: str
    source: Literal["mcp_ide", "bitbucket_pr", "judge_sim"]
    pr_id: str | None
    jira_issue_key: str
    commit_sha: str | None
    status: Literal["PASS", "BLOCKED", "NEEDS_REVIEW", "OVERRIDDEN"]
    violations_json: list[dict[str, Any]]
    tier2_status: str
    latency_ms: int


class WaiverAuditEntry(TypedDict):
    seq: int
    waiver_id: str
    run_id: str
    adr_page_id: str
    approver_account_id: str
    reason: str
    prev_hash: str
    entry_hash: str
    created_at: str

