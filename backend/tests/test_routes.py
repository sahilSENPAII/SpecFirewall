from pathlib import Path
from types import SimpleNamespace
import os
import time
import uuid

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import pytest

from app.api import routes
from app.core import forge_auth
from app.core.config import Settings
from app.core.forge_auth import require_forge_invocation
from app.main import app

client = TestClient(app)
WAIVER = {"adr_page_id": "adr-1", "approver_account_id": "acct-1", "reason": "approved exception"}


@pytest.fixture
def trusted_request(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, require_forge_invocation, lambda: None)


def test_protected_routes_require_a_valid_forge_installation(monkeypatch):
    app_id = "ari:cloud:ecosystem::app/test-app"
    installation_id = "ari:cloud:ecosystem::installation/test-installation"
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    monkeypatch.setattr(
        forge_auth, "settings", Settings(forge_app_id=app_id, forge_installation_ids=(installation_id,))
    )
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        forge_auth.jwks, "get_signing_key_from_jwt", lambda _: SimpleNamespace(key=signing_key.public_key())
    )
    claims = {
        "iss": "forge/invocation-token",
        "aud": app_id,
        "exp": int(time.time()) + 60,
        "app": {"id": app_id, "installationId": installation_id},
    }

    def auth(payload):
        token = jwt.encode(payload, signing_key, algorithm="RS256", headers={"kid": "test"})
        return {"Authorization": f"Bearer {token}"}

    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/verdict/abc").status_code == 401
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}).status_code == 401
    assert client.get("/verdict/abc", headers=auth({**claims, "aud": "other-app"})).status_code == 401
    other_installation = {**claims["app"], "installationId": "other-installation"}
    assert client.get("/verdict/abc", headers=auth({**claims, "app": other_installation})).status_code == 401
    assert client.get("/verdict/abc", headers=auth({**claims, "exp": 1})).status_code == 401
    assert client.get("/verdict/abc", headers=auth(claims)).json() == {
        "detail": "database is not configured: DATABASE_URL is not set"
    }


def test_routes_return_503_without_database_url(monkeypatch, trusted_request):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    assert client.get("/verdict/abc").status_code == 503
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}).status_code == 503


def test_routes_return_503_when_database_is_unreachable(monkeypatch, trusted_request):
    monkeypatch.setattr(routes, "settings", Settings(database_url="postgresql://x:x@127.0.0.1:1/x"))
    verdict = client.get("/verdict/abc")
    waiver = client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER})
    assert (verdict.status_code, verdict.json()) == (503, {"detail": "database unavailable"})
    assert (waiver.status_code, waiver.json()) == (503, {"detail": "database unavailable"})


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_verdict_and_waiver_against_database(trusted_request):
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
