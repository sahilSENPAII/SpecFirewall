"""HTTP route map; handlers not built yet return 501."""

from collections.abc import Iterator
import uuid

from fastapi import APIRouter, Depends, HTTPException
import psycopg

from app.core.config import settings
from app.db.waiver_chain import append_waiver, verify_chain
from app.schemas import (
    CompileADRRequest,
    ContractRequest,
    VerdictResponse,
    VerifyDiffRequest,
    WaiverRequest,
    WaiverResponse,
)

router = APIRouter()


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


@router.post("/compile-adr", tags=["adrs"])
def compile_adr(payload: CompileADRRequest) -> None:
    _not_implemented("ADR compilation")


@router.post("/contract", tags=["contracts"])
def build_contract(payload: ContractRequest) -> None:
    _not_implemented("Pre-flight contract generation")


@router.post("/verify-diff", tags=["verification"])
def verify_diff(payload: VerifyDiffRequest) -> None:
    _not_implemented("Diff verification")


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
    chain_valid, _ = verify_chain(conn)
    return WaiverResponse(
        waiver_id=entry["waiver_id"],
        prev_hash=entry["prev_hash"],
        entry_hash=entry["entry_hash"],
        chain_valid=chain_valid,
    )

