"""ADR and pre-flight contract persistence types."""

from typing import Any, Literal, TypedDict


class CompiledADR(TypedDict):
    adr_page_id: str
    confluence_version: int
    title: str
    owner_account_id: str
    module_patterns: list[str]
    compiled_rules_json: dict[str, Any]
    raw_text_hash: str
    updated_at: str


class ContractOwner(TypedDict):
    account_id: str
    display_name: str
    team: str


class GoverningRule(TypedDict):
    rule_id: str
    adr_page_id: str
    adr_version: int
    tier: Literal[1, 2]
    severity: Literal["BLOCK", "WARN"]
    rule: str
    quote: str


class PreflightContract(TypedDict):
    contract_id: str
    jira_issue_key: str
    epic_key: str | None
    resolved_adr_ids: list[str]
    owner_map_json: dict[str, ContractOwner]
    governing_rules_json: list[GoverningRule]
    contract_markdown: str
    created_at: str

