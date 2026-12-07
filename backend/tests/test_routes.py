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
from app.core.config import Settings
from app.main import app

client = TestClient(app)
WAIVER = {"adr_page_id": "adr-1", "approver_account_id": "acct-1", "reason": "approved exception"}
FORGE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
APP_ID = Settings().forge_app_id


def forge_token(key=FORGE_KEY, **claims):
    now = int(time.time())
    payload = {"iss": "forge/invocation-token", "aud": APP_ID, "app": {"id": APP_ID}, "iat": now, "nbf": now, "exp": now + 3600}
    return jwt.encode(payload | claims, key, algorithm="RS256")


AUTH = {"Authorization": f"Bearer {forge_token()}"}


@pytest.fixture(autouse=True)
def forge_jwks(monkeypatch):
    monkeypatch.setattr(routes, "jwks_client", SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=FORGE_KEY.public_key())))


def test_health_needs_no_token():
    assert client.get("/health").status_code == 200


def test_valid_forge_token_passes(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    assert client.get("/verdict/abc", headers=AUTH).status_code == 503


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        forge_token(),
        f"Bearer {forge_token(aud='ari:cloud:ecosystem::app/other')}",
        f"Bearer {forge_token(iss='someone-else')}",
        f"Bearer {forge_token(app={'id': 'ari:cloud:ecosystem::app/other'})}",
        f"Bearer {forge_token(exp=int(time.time()) - 60)}",
        f"Bearer {forge_token(key=rsa.generate_private_key(public_exponent=65537, key_size=2048))}",
        "Bearer not-a-jwt",
    ],
    ids=["missing", "no-bearer-scheme", "wrong-audience", "wrong-issuer", "wrong-app-id", "expired", "bad-signature", "malformed"],
)
def test_invalid_forge_token_returns_401(authorization):
    headers = {"Authorization": authorization} if authorization else {}
    for response in (client.get("/verdict/abc", headers=headers), client.post("/waiver", json={}, headers=headers)):
        assert (response.status_code, response.json()) == (401, {"detail": "invalid forge invocation token"})


def test_routes_return_503_without_database_url(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    assert client.get("/verdict/abc", headers=AUTH).status_code == 503
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}, headers=AUTH).status_code == 503


def test_routes_return_503_when_database_is_unreachable(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url="postgresql://x:x@127.0.0.1:1/x"))
    verdict = client.get("/verdict/abc", headers=AUTH)
    waiver = client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}, headers=AUTH)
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

    verdict = client.get(f"/verdict/{commit_sha}", headers=AUTH)
    assert verdict.status_code == 200
    assert verdict.json() == {"run_id": new_run, "status": "BLOCKED", "violations": [{"rule_id": "ADR-001-R2"}]}
    assert client.get(f"/verdict/{uuid.uuid4().hex}", headers=AUTH).json() == {"detail": "no verdict for commit"}
    assert client.get(f"/verdict/{uuid.uuid4().hex}", headers=AUTH).status_code == 404

    waiver = client.post("/waiver", json={"run_id": new_run.upper(), **WAIVER}, headers=AUTH)
    assert waiver.status_code == 200
    assert waiver.json()["chain_valid"] is True
    assert client.post("/waiver", json={"run_id": str(uuid.uuid4()), **WAIVER}, headers=AUTH).status_code == 404
    assert client.post("/waiver", json={"run_id": "not-a-uuid", **WAIVER}, headers=AUTH).status_code == 404
