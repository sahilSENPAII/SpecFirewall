"""HTTP route map; handlers not built yet return 501."""

from collections.abc import Iterator
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException
import jwt
import psycopg

from app.ast_engine import orchestrator
from app.core.config import settings
from app.db.waiver_chain import append_waiver, verify_chain
from app.schemas import (
    CompileADRRequest,
    ContractRequest,
    VerdictResponse,
    VerificationResponse,
    VerifyDiffRequest,
    WaiverRequest,
    WaiverResponse,
)

FORGE_JWKS_URL = "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json"
# Caches the key set for 5 minutes and refetches when a token names an unknown key id.
jwks_client = jwt.PyJWKClient(FORGE_JWKS_URL)


def verify_forge_invocation_token(authorization: str | None = Header(default=None)) -> None:
    scheme, _, token = (authorization or "").partition(" ")
    try:
        if scheme.lower() != "bearer" or not token:
            raise jwt.InvalidTokenError("missing bearer token")
        claims = jwt.decode(
            token,
            jwks_client.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=settings.forge_app_id,
            issuer="forge/invocation-token",
            options={"require": ["exp", "iss", "aud"]},
        )
        if claims.get("app", {}).get("id") != settings.forge_app_id:
            raise jwt.InvalidTokenError("app.id does not match")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="invalid forge invocation token") from None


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


@router.post("/compile-adr", tags=["adrs"])
def compile_adr(payload: CompileADRRequest) -> None:
    _not_implemented("ADR compilation")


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

