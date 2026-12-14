"""Merge linked ADRs, owners, and compiled rules into a pre-flight contract."""

import uuid

import psycopg
from psycopg.types.json import Jsonb

from app.schemas import ContractRequest, ContractResponse


def first_per_quote(rules: list[dict]) -> list[dict]:
    """Show one rule per cited ADR sentence: Tier 1 and Tier 2 often compile the same sentence twice."""
    shown: dict[str, dict] = {}
    for rule in rules:
        shown.setdefault(rule["quote"].strip(), rule)
    return list(shown.values())


def build_contract(conn: psycopg.Connection, payload: ContractRequest) -> ContractResponse:
    """Snapshot the compiled rules of the linked ADRs, render the markdown and store the contract."""
    pages = list({page.page_id: page for page in payload.adr_pages}.values())
    rows = conn.execute(
        "SELECT adr_page_id, confluence_version, compiled_rules_json FROM compiled_adrs WHERE adr_page_id = ANY(%s)",
        ([page.page_id for page in pages],),
    ).fetchall()
    versions = {page_id: version for page_id, version, _ in rows}
    rules_by_page = {
        page_id: [{**rule, "adr_version": version} for rule in compiled_rules["rules"]] for page_id, version, compiled_rules in rows
    }
    governing_rules = [rule for page in pages for rule in rules_by_page.get(page.page_id, [])]

    lines = [f"# Pre-flight contract for {payload.issue_key}", ""]
    if payload.epic_key:
        lines += [f"Epic: {payload.epic_key}", ""]
    for page in pages:
        if page.page_id not in versions:
            continue
        owner = payload.owner_map.get(page.page_id)
        owner_text = f"{owner.display_name} ({owner.team})" if owner else "not listed"
        lines += [f"## {page.title}", "", f"[Open in Confluence]({page.url}) · Owner: {owner_text} · Version {versions[page.page_id]}", ""]
        for rule in first_per_quote(rules_by_page[page.page_id]):
            lines += [f"- **{rule['severity']}** {rule['rule']}", "  > " + rule["quote"].replace("\n", "\n  > ")]
        if not rules_by_page[page.page_id]:
            lines.append("No rules were compiled from this ADR.")
        lines.append("")
    uncompiled = [page for page in pages if page.page_id not in versions]
    if uncompiled:
        lines += ["## Not yet compiled", ""] + [f"- [{page.title}]({page.url}), version {page.version}" for page in uncompiled] + [""]
    checklist = [
        f"- [ ] {rule['rule']} ({page.title})"
        for page in pages
        for rule in first_per_quote([rule for rule in rules_by_page.get(page.page_id, []) if rule["severity"] == "BLOCK"])
    ]
    lines += ["## Before you open a PR", ""] + (checklist or ["No blocking rules apply to this issue."])
    contract_markdown = "\n".join(lines) + "\n"

    contract_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO preflight_contracts (contract_id, jira_issue_key, epic_key, resolved_adr_ids, owner_map_json,"
        " governing_rules_json, contract_markdown) VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (
            contract_id,
            payload.issue_key,
            payload.epic_key,
            [page.page_id for page in pages],
            Jsonb({page_id: owner.model_dump() for page_id, owner in payload.owner_map.items()}),
            Jsonb(governing_rules),
            contract_markdown,
        ),
    )
    return ContractResponse(
        contract_id=contract_id,
        contract_markdown=contract_markdown,
        governing_rules=governing_rules,
        owners=[{"adr_page_id": page_id, **owner.model_dump()} for page_id, owner in payload.owner_map.items()],
    )
