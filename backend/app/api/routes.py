"""Draft HTTP route map; product handlers are intentionally unimplemented."""

from fastapi import APIRouter, HTTPException

from app.schemas import (
    CompileADRRequest,
    ContractRequest,
    VerifyDiffRequest,
    WaiverRequest,
)

router = APIRouter()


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
def get_verdict(commit_sha: str) -> None:
    _not_implemented("Cached verdict lookup")


@router.post("/waiver", tags=["waivers"])
def create_waiver(payload: WaiverRequest) -> None:
    _not_implemented("Waiver creation")

