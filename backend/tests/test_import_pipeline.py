"""Run the demo import rules through compilation, contract storage and cached verdicts."""

import os
from pathlib import Path
from unittest.mock import AsyncMock
import uuid

import psycopg
import pytest

from app.a2a.contract_builder import build_contract
from app.api import routes
from app.ast_engine.orchestrator import verify_diff
from app.schemas import ADRPage, CompileADRRequest, ContractRequest, VerifyDiffRequest


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
@pytest.mark.asyncio
@pytest.mark.parametrize("adr,path,bad,good", [
    ("ADR-001", "services/checkout/cart.py", "from payments import ledger", "from events import publish_event"),
    ("ADR-004", "services/checkout/web.ts", "import axios from 'axios';", "import { paymentsHttpClient } from './http';"),
])
async def test_snapshot_to_cached_verdict(monkeypatch, adr, path, bad, good):
    root = Path(__file__).parents[2]
    body = next((root / "demo-repo/adrs").glob(f"{adr}-*.md")).read_text(encoding="utf-8")
    monkeypatch.setattr(routes.GroqGeminiClient, "generate_json", AsyncMock(return_value={"rules": []}))
    page_id = uuid.uuid4().hex
    issue = f"TEST-{uuid.uuid4().int}"
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.transaction(force_rollback=True):
        for migration in sorted((root / "backend/migrations").glob("*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"))
        page = ADRPage(page_id=page_id, version=1, title=adr, url=f"https://example.invalid/pages/{page_id}")
        request = CompileADRRequest(page_id=page_id, version=1, title=adr, body_text=body, owner_account_id="test")
        compiled = await routes.compile_adr(request, conn)
        assert compiled.tier1_count == (1 if adr == "ADR-001" else 3)
        contract = build_contract(conn, ContractRequest(issue_key=issue, adr_pages=[page], owner_map={}))
        latest = routes.get_latest_contract(issue, conn)
        assert latest.governing_rules == contract.governing_rules
        for code, expected in [(bad, "BLOCKED"), (good, "PASS")]:
            sha = uuid.uuid4().hex + "abc12345"
            payload = VerifyDiffRequest(
                issue_key=issue, source="bitbucket_pr", commit_sha=sha, pr_id="2",
                unified_diff=f"--- a/{path}\n+++ b/{path}\n@@ -0,0 +1 @@\n+{code}\n",
            )
            result = await verify_diff(conn, payload)
            cached = routes.get_verdict(sha, conn)
            assert result.status == cached.status == expected
            assert cached.run_id == result.run_id
            if expected == "BLOCKED":
                finding, = cached.violations
                assert finding["quote"] in body
                assert (finding["adr_page_id"], finding["file"], finding["line"]) == (page_id, path, 1)
            else:
                assert cached.violations == []
