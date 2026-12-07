"""Verification pipeline: Tier 1, Tier 2, verdict, and the persisted run."""

import time
import uuid

import psycopg
from psycopg.types.json import Jsonb

from app.ast_engine import calls_schema, diff_imports
from app.llm import judge
from app.llm.client import LLMUnavailable
from app.schemas import VerificationResponse, VerifyDiffRequest


async def verify_diff(conn: psycopg.Connection, payload: VerifyDiffRequest) -> VerificationResponse:
    start = time.monotonic()
    row = conn.execute(
        "SELECT contract_id, governing_rules_json FROM preflight_contracts"
        " WHERE jira_issue_key = %s ORDER BY created_at DESC LIMIT 1",
        (payload.issue_key,),
    ).fetchone()
    if row is not None:
        contract_id, rules = row
    else:
        contract_id = None
        compiled = conn.execute("SELECT compiled_rules_json FROM compiled_adrs ORDER BY adr_page_id").fetchall()
        rules = [rule for (compiled_rules,) in compiled for rule in compiled_rules["rules"]]

    tier1_rules = [rule for rule in rules if rule["tier"] == 1]
    tier2_rules = [rule for rule in rules if rule["tier"] == 2]
    findings = diff_imports.check(payload.unified_diff, tier1_rules) + calls_schema.check(payload.unified_diff, tier1_rules)

    if not tier2_rules:
        tier2_status = "SKIPPED"
    else:
        try:
            # shortcut: diff_imports has no hunk parser yet, so the whole diff is one hunk; split once it exists.
            findings += await judge.evaluate([{"diff": payload.unified_diff}], tier2_rules)
            tier2_status = "OK"
        except LLMUnavailable:
            tier2_status = "TIER2_UNAVAILABLE"

    violations = [finding for finding in findings if finding.get("citation_valid", True)]
    needs_review = [finding for finding in findings if not finding.get("citation_valid", True)]
    if any(finding["severity"] == "BLOCK" for finding in violations):
        status = "BLOCKED"
    elif needs_review:
        status = "NEEDS_REVIEW"
    else:
        status = "PASS"

    run_id = str(uuid.uuid4())
    latency_ms = round((time.monotonic() - start) * 1000)
    conn.execute(
        "INSERT INTO verification_runs (run_id, source, pr_id, jira_issue_key, commit_sha, status,"
        " violations_json, tier2_status, latency_ms, contract_id)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            run_id,
            payload.source,
            payload.pr_id,
            payload.issue_key,
            payload.commit_sha,
            status,
            Jsonb(violations + needs_review),
            tier2_status,
            latency_ms,
            contract_id,
        ),
    )
    return VerificationResponse(
        run_id=run_id,
        status=status,
        violations=violations,
        needs_review=needs_review,
        tier2_status=tier2_status,
        latency_ms=latency_ms,
    )
