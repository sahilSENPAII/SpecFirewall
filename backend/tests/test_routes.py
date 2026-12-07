from pathlib import Path
import os
import uuid

from fastapi.testclient import TestClient
import pytest

from app.api import routes
from app.core.config import Settings
from app.main import app

client = TestClient(app)
WAIVER = {"adr_page_id": "adr-1", "approver_account_id": "acct-1", "reason": "approved exception"}


def test_routes_return_503_without_database_url(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    assert client.get("/verdict/abc").status_code == 503
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}).status_code == 503


def test_routes_return_503_when_database_is_unreachable(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url="postgresql://x:x@127.0.0.1:1/x"))
    verdict = client.get("/verdict/abc")
    waiver = client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER})
    assert (verdict.status_code, verdict.json()) == (503, {"detail": "database unavailable"})
    assert (waiver.status_code, waiver.json()) == (503, {"detail": "database unavailable"})


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_verdict_and_waiver_against_database():
    import psycopg

    commit_sha = uuid.uuid4().hex
    old_run, new_run = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        for migration in sorted((Path(__file__).parents[1] / "migrations").glob("*.sql")):
            conn.execute(migration.read_text())
        insert = (
            "INSERT INTO verification_runs (run_id, source, jira_issue_key, commit_sha, status,"
            " violations_json, tier2_status, latency_ms, created_at)"
            " VALUES (%s, 'bitbucket_pr', 'PAY-2', %s, %s, %s, 'OK', 0, now() - %s::interval)"
        )
        conn.execute(insert, (old_run, commit_sha, "PASS", "[]", "1 minute"))
        conn.execute(insert, (new_run, commit_sha, "BLOCKED", '[{"rule_id": "ADR-001-R2"}]', "0 seconds"))

    verdict = client.get(f"/verdict/{commit_sha}")
    assert verdict.status_code == 200
    assert verdict.json() == {"run_id": new_run, "status": "BLOCKED", "violations": [{"rule_id": "ADR-001-R2"}]}
    assert client.get(f"/verdict/{uuid.uuid4().hex}").json() == {"detail": "no verdict for commit"}
    assert client.get(f"/verdict/{uuid.uuid4().hex}").status_code == 404

    waiver = client.post("/waiver", json={"run_id": new_run.upper(), **WAIVER})
    assert waiver.status_code == 200
    assert waiver.json()["chain_valid"] is True
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}).status_code == 404
    assert client.post("/waiver", json={"run_id": "not-a-uuid", **WAIVER}).status_code == 404
