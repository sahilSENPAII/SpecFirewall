"""ADR and pre-flight contract persistence types (schema draft)."""

from typing import Any, TypedDict


class CompiledADR(TypedDict):
    adr_page_id: str
    confluence_version: str
    title: str
    owner_account_id: str
    module_patterns: list[str]
    compiled_rules_json: dict[str, Any]
    raw_text_hash: str
    updated_at: str


class PreflightContract(TypedDict):
    jira_issue_key: str
    epic_key: str | None
    resolved_adr_ids: list[str]
    owner_map_json: dict[str, Any]
    contract_markdown: str
    created_at: str

