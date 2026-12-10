"""Initial request and response shapes shared with Forge integrations."""

from typing import Any, Literal

from pydantic import BaseModel


class CompileADRRequest(BaseModel):
    page_id: str
    version: int
    title: str
    body_text: str
    owner_account_id: str


class CompileADRResponse(BaseModel):
    status: Literal["compiled", "cached"]
    tier1_count: int
    tier2_count: int
    rejected_quotes: int


class ADRPage(BaseModel):
    page_id: str
    title: str
    version: int
    url: str


class Owner(BaseModel):
    account_id: str
    display_name: str
    team: str


class ContractRequest(BaseModel):
    issue_key: str
    epic_key: str | None = None
    adr_pages: list[ADRPage]
    owner_map: dict[str, Owner]


class ContractResponse(BaseModel):
    contract_id: str
    contract_markdown: str
    governing_rules: list[dict[str, Any]]
    owners: list[dict[str, Any]]


class VerifyDiffRequest(BaseModel):
    issue_key: str
    source: Literal["mcp_ide", "bitbucket_pr", "judge_sim"]
    unified_diff: str
    pr_id: str | None = None
    commit_sha: str | None = None


class VerificationResponse(BaseModel):
    run_id: str
    status: Literal["PASS", "BLOCKED", "NEEDS_REVIEW", "OVERRIDDEN"]
    violations: list[dict[str, Any]]
    needs_review: list[dict[str, Any]]
    tier2_status: str
    latency_ms: int


class VerdictResponse(BaseModel):
    run_id: str
    status: Literal["PASS", "BLOCKED", "NEEDS_REVIEW", "OVERRIDDEN"]
    violations: list[dict[str, Any]]


class WaiverRequest(BaseModel):
    run_id: str
    adr_page_id: str
    approver_account_id: str
    reason: str


class WaiverResponse(BaseModel):
    waiver_id: str
    prev_hash: str
    entry_hash: str
    chain_valid: bool
    status: Literal["PASS", "BLOCKED", "NEEDS_REVIEW", "OVERRIDDEN"]

