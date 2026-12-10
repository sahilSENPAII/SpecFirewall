"""HTTP route map; handlers not built yet return 501."""

from collections.abc import Iterator
import hashlib
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException
import psycopg
from psycopg.types.json import Jsonb
from starlette.concurrency import run_in_threadpool

from app.ast_engine import orchestrator
from app.core.config import settings
from app.core.forge_auth import verify_forge_invocation_token
from app.db.waiver_chain import append_waiver, verify_chain
from app.llm.client import GroqGeminiClient, LLMUnavailable
from app.llm.compiler_tier1 import compile_tier1
from app.llm.compiler_tier2 import compile_tier2
from app.schemas import (
    CompileADRRequest,
    CompileADRResponse,
    ContractRequest,
    VerdictResponse,
    VerificationResponse,
    VerifyDiffRequest,
    WaiverRequest,
    WaiverResponse,
)

router = APIRouter(dependencies=[Depends(verify_forge_invocation_token)])


def get_conn() -> Iterator[psycopg.Connection]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="database is not configured: DATABASE_URL is not set")
    try:
        conn = psycopg.connect(settings.database_url, connect_timeout=5)
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="database unavailable") from None
    with conn:
        yield conn


def _not_implemented(operation: str) -> None:
    raise HTTPException(status_code=501, detail=f"{operation} is not implemented yet")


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
def build_contract(payload: ContractRequest) -> None:
    _not_implemented("Pre-flight contract generation")


@router.post("/verify-diff", tags=["verification"])
async def verify_diff(payload: VerifyDiffRequest, conn: psycopg.Connection = Depends(get_conn)) -> VerificationResponse:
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

