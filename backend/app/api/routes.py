"""HTTP route map."""

from collections import Counter
from collections.abc import Iterator
import hashlib
from typing import Any, get_args
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from starlette.concurrency import run_in_threadpool

from app.a2a import contract_builder
from app.ast_engine import orchestrator
from app.ast_engine.diff import parse
from app.core.config import settings
from app.core.forge_auth import verify_forge_invocation_token
from app.db.waiver_chain import append_waiver, verify_chain
from app.llm.client import GroqGeminiClient, LLMUnavailable
from app.llm.compiler_tier1 import compile_tier1
from app.llm.compiler_tier2 import compile_tier2
from app.schemas import (
    CompileADRRequest,
    CompileADRResponse,
    ComplianceSummary,
    ContractRequest,
    ContractResponse,
    LatestContractResponse,
    RunSource,
    RunStatus,
    RunSummary,
    VerdictResponse,
    VerificationResponse,
    VerifyDiffRequest,
    WaiverRequest,
    WaiverResponse,
)

router = APIRouter(dependencies=[Depends(verify_forge_invocation_token)])
# A confirmed BLOCK finding; needs-review items (citation_valid false) are not counted as violations.
BLOCK_FINDING = "f->>'severity' = 'BLOCK' AND coalesce((f->>'citation_valid')::boolean, true)"


def get_conn() -> Iterator[psycopg.Connection]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="database is not configured: DATABASE_URL is not set")
    try:
        conn = psycopg.connect(settings.database_url, connect_timeout=5)
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="database unavailable") from None
    with conn:
        yield conn


def _cached(compiled_rules: dict[str, Any]) -> CompileADRResponse:
    tiers = [rule["tier"] for rule in compiled_rules["rules"]]
    return CompileADRResponse(status="cached", tier1_count=tiers.count(1), tier2_count=tiers.count(2), rejected_quotes=0)


@router.post("/compile-adr", tags=["adrs"])
async def compile_adr(payload: CompileADRRequest, conn: psycopg.Connection = Depends(get_conn)) -> CompileADRResponse:
    raw_text_hash = hashlib.sha256(payload.body_text.encode()).hexdigest()
    stored = (
        await run_in_threadpool(
            conn.execute,
            "SELECT confluence_version, raw_text_hash, compiled_rules_json FROM compiled_adrs WHERE adr_page_id = %s",
            (payload.page_id,),
        )
    ).fetchone()
    # A stale request (the stored version is newer) or an unchanged body skips the model.
    if stored is not None and (stored[0] > payload.version or stored[1] == raw_text_hash):
        stored_version, _, compiled_rules = stored
        if stored_version < payload.version:
            compiled_rules = {"rules": [{**rule, "adr_version": payload.version} for rule in compiled_rules["rules"]]}
            await run_in_threadpool(
                conn.execute,
                "UPDATE compiled_adrs SET confluence_version = %s, title = %s, owner_account_id = %s,"
                " compiled_rules_json = %s, updated_at = now()"
                " WHERE adr_page_id = %s AND raw_text_hash = %s AND confluence_version < %s",
                (
                    payload.version,
                    payload.title,
                    payload.owner_account_id,
                    Jsonb(compiled_rules),
                    payload.page_id,
                    raw_text_hash,
                    payload.version,
                ),
            )
        return _cached(compiled_rules)

    tier1 = compile_tier1(payload.body_text)
    try:
        tier2, rejected_quotes = await compile_tier2(payload.body_text, GroqGeminiClient())
    except LLMUnavailable:
        raise HTTPException(status_code=503, detail="llm unavailable") from None
    semantic = [{"severity": rule["severity"], "rule": rule["rule"], "quote": rule["quote"]} for rule in tier2]
    rules = [
        {**rule, "rule_id": f"{payload.page_id}-T{tier}-R{index}", "adr_page_id": payload.page_id, "adr_version": payload.version, "tier": tier}
        for tier, tier_rules in ((1, tier1), (2, semantic))
        for index, rule in enumerate(tier_rules, 1)
    ]
    written = (
        await run_in_threadpool(
            conn.execute,
            "INSERT INTO compiled_adrs (adr_page_id, confluence_version, title, owner_account_id, module_patterns,"
            " compiled_rules_json, raw_text_hash, updated_at) VALUES (%s, %s, %s, %s, %s, %s, %s, now())"
            " ON CONFLICT (adr_page_id) DO UPDATE SET confluence_version = EXCLUDED.confluence_version,"
            " title = EXCLUDED.title, owner_account_id = EXCLUDED.owner_account_id, module_patterns = EXCLUDED.module_patterns,"
            " compiled_rules_json = EXCLUDED.compiled_rules_json, raw_text_hash = EXCLUDED.raw_text_hash, updated_at = now()"
            " WHERE compiled_adrs.confluence_version <= EXCLUDED.confluence_version RETURNING 1",
            (
                payload.page_id,
                payload.version,
                payload.title,
                payload.owner_account_id,
                sorted({pattern for rule in tier2 for pattern in rule["module_patterns"]}),
                Jsonb({"rules": rules}),
                raw_text_hash,
            ),
        )
    ).fetchone()
    if written is None:
        # A newer version was stored while this one compiled.
        stored_rules = (
            await run_in_threadpool(
                conn.execute, "SELECT compiled_rules_json FROM compiled_adrs WHERE adr_page_id = %s", (payload.page_id,)
            )
        ).fetchone()[0]
        return _cached(stored_rules)
    return CompileADRResponse(
        status="compiled", tier1_count=len(tier1), tier2_count=len(tier2), rejected_quotes=rejected_quotes
    )


@router.post("/contract", tags=["contracts"])
async def build_contract(payload: ContractRequest, conn: psycopg.Connection = Depends(get_conn)) -> ContractResponse:
    return await run_in_threadpool(contract_builder.build_contract, conn, payload)


@router.get("/contract/{issue_key}/latest", tags=["contracts"])
def get_latest_contract(issue_key: str, conn: psycopg.Connection = Depends(get_conn)) -> LatestContractResponse:
    row = conn.execute(
        "SELECT contract_id, epic_key, contract_markdown, governing_rules_json, owner_map_json, created_at"
        " FROM preflight_contracts WHERE jira_issue_key = %s ORDER BY created_at DESC LIMIT 1",
        (issue_key,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="no contract for issue")
    contract_id, epic_key, contract_markdown, governing_rules, owner_map, created_at = row
    return LatestContractResponse(
        contract_id=str(contract_id),
        issue_key=issue_key,
        epic_key=epic_key,
        contract_markdown=contract_markdown,
        governing_rules=governing_rules,
        owners=[{"adr_page_id": page_id, **owner} for page_id, owner in owner_map.items()],
        created_at=created_at,
    )


@router.post("/verify-diff", tags=["verification"])
async def verify_diff(payload: VerifyDiffRequest, conn: psycopg.Connection = Depends(get_conn)) -> VerificationResponse:
    try:
        parse(payload.unified_diff)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"invalid unified diff: {exc}") from None
    return await orchestrator.verify_diff(conn, payload)


@router.get("/verdict/{commit_sha}", tags=["verification"])
def get_verdict(commit_sha: str, conn: psycopg.Connection = Depends(get_conn)) -> VerdictResponse:
    row = conn.execute(
        "SELECT run_id, status, violations_json FROM verification_runs"
        " WHERE commit_sha = %s ORDER BY created_at DESC LIMIT 1",
        (commit_sha,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="no verdict for commit")
    return VerdictResponse(run_id=str(row[0]), status=row[1], violations=row[2])


@router.post("/waiver", tags=["waivers"])
def create_waiver(payload: WaiverRequest, conn: psycopg.Connection = Depends(get_conn)) -> WaiverResponse:
    try:
        # Canonical form, so the hashed run_id matches what verify_chain reads back.
        run_id = str(uuid.UUID(payload.run_id))
    except ValueError:
        raise HTTPException(status_code=404, detail="no verification run with this run_id") from None
    if conn.execute("SELECT 1 FROM verification_runs WHERE run_id = %s", (run_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="no verification run with this run_id")
    entry = append_waiver(conn, run_id, payload.adr_page_id, payload.approver_account_id, payload.reason)
    # Same transaction as the append; the chain lock is held until commit, so concurrent waivers see each other.
    status, findings = conn.execute(
        "SELECT status, violations_json FROM verification_runs WHERE run_id = %s", (run_id,)
    ).fetchone()
    blocking = {f.get("adr_page_id") for f in findings if f.get("severity") == "BLOCK" or not f.get("citation_valid", True)}
    waived = {adr for (adr,) in conn.execute("SELECT adr_page_id FROM waiver_audit_log WHERE run_id = %s", (run_id,))}
    if status in ("BLOCKED", "NEEDS_REVIEW") and blocking and blocking <= waived:
        status = "OVERRIDDEN"
        conn.execute("UPDATE verification_runs SET status = %s WHERE run_id = %s", (status, run_id))
    chain_valid, _ = verify_chain(conn)
    return WaiverResponse(
        waiver_id=entry["waiver_id"],
        prev_hash=entry["prev_hash"],
        entry_hash=entry["entry_hash"],
        chain_valid=chain_valid,
        status=status,
    )



@router.get("/runs", tags=["verification"])
def list_runs(
    status: RunStatus | None = None,
    source: RunSource | None = None,
    issue_key: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    conn: psycopg.Connection = Depends(get_conn),
) -> list[RunSummary]:
    rows = conn.cursor(row_factory=dict_row).execute(
        "SELECT run_id::text AS run_id, source, pr_id, jira_issue_key, commit_sha, status, tier2_status, latency_ms,"
        " created_at, (SELECT count(*) FROM jsonb_array_elements(violations_json) f"
        "  WHERE coalesce((f->>'citation_valid')::boolean, true)) AS violation_count,"
        " ARRAY(SELECT DISTINCT f->>'adr_page_id' FROM jsonb_array_elements(violations_json) f"
        f"  WHERE {BLOCK_FINDING} ORDER BY 1) AS blocking_adr_page_ids"
        " FROM verification_runs"
        " WHERE (%(status)s::text IS NULL OR status = %(status)s) AND (%(source)s::text IS NULL OR source = %(source)s)"
        " AND (%(issue_key)s::text IS NULL OR jira_issue_key = %(issue_key)s)"
        " ORDER BY created_at DESC LIMIT %(limit)s",
        {"status": status, "source": source, "issue_key": issue_key, "limit": limit},
    ).fetchall()
    return [RunSummary(**row) for row in rows]


@router.get("/compliance/summary", tags=["compliance"])
def compliance_summary(
    days: int = Query(7, ge=1, le=90), conn: psycopg.Connection = Depends(get_conn)
) -> ComplianceSummary:
    window = "created_at >= now() - %(days)s::int * interval '1 day'"
    params = {"days": days}
    total, needs_review_rate, tier2_unavailable_rate, p50, p95 = conn.execute(
        "SELECT count(*),"
        " coalesce(count(*) FILTER (WHERE status = 'NEEDS_REVIEW')::float / nullif(count(*), 0), 0),"
        " coalesce(count(*) FILTER (WHERE tier2_status = 'TIER2_UNAVAILABLE')::float / nullif(count(*), 0), 0),"
        " percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms),"
        " percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)"
        f" FROM verification_runs WHERE {window}",
        params,
    ).fetchone()
    by_status, by_source = Counter(), Counter()
    for status, source, count in conn.execute(
        f"SELECT status, source, count(*) FROM verification_runs WHERE {window} GROUP BY status, source", params
    ):
        by_status[status] += count
        by_source[source] += count
    findings = (
        "FROM verification_runs r CROSS JOIN LATERAL jsonb_array_elements(r.violations_json) f"
        " LEFT JOIN compiled_adrs c ON c.adr_page_id = f->>'adr_page_id'"
        f" WHERE r.{window} AND {BLOCK_FINDING}"
    )
    top_adr_pages = conn.execute(
        f"SELECT f->>'adr_page_id', c.title, count(*) {findings} GROUP BY 1, 2 ORDER BY 3 DESC, 1 LIMIT 5", params
    ).fetchall()
    top_rules = conn.execute(
        f"SELECT f->>'rule_id', f->>'adr_page_id', count(*) {findings} GROUP BY 1, 2 ORDER BY 3 DESC, 1 LIMIT 5", params
    ).fetchall()
    waiver_count = conn.execute(f"SELECT count(*) FROM waiver_audit_log WHERE {window}", params).fetchone()[0]
    return ComplianceSummary(
        days=days,
        total_runs=total,
        by_status={status: by_status[status] for status in get_args(RunStatus)},
        by_source={source: by_source[source] for source in get_args(RunSource)},
        needs_review_rate=needs_review_rate,
        tier2_unavailable_rate=tier2_unavailable_rate,
        latency_p50_ms=p50,
        latency_p95_ms=p95,
        top_adr_pages=[{"adr_page_id": page, "title": title, "block_findings": count} for page, title, count in top_adr_pages],
        top_rules=[{"rule_id": rule, "adr_page_id": page, "block_findings": count} for rule, page, count in top_rules],
        waiver_count=waiver_count,
        chain_valid=verify_chain(conn)[0],
    )

@router.post("/a2a/json-rpc", tags=["agents"])
async def agent_rpc(request: Request, conn: psycopg.Connection = Depends(get_conn, scope="request")):
    from app.a2a.sse_server import handle

    return await handle(request, conn)
