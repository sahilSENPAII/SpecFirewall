from pathlib import Path
import json
from types import SimpleNamespace
import asyncio
import difflib
import hashlib
import importlib
import os
import time
import uuid

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import psycopg
from psycopg.types.json import Jsonb
import pytest

from app.api import routes
from app.ast_engine import calls_schema, diff_imports
from app.core import config, forge_auth
from app.db.waiver_chain import append_waiver
from app.core.config import Settings
from app.db.models_adr import GoverningRule
from app.llm import judge
from app.llm.client import LLMUnavailable
from app.main import app
from app.schemas import CompileADRRequest

client = TestClient(app)
WAIVER = {"adr_page_id": "adr-1", "approver_account_id": "acct-1", "reason": "approved exception"}
FORGE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
APP_ID = Settings().forge_app_ids[0]
SITE_APP_ID = "ari:cloud:ecosystem::app/test-site-app"
INSTALLATION_ID = "ari:cloud:ecosystem::installation/test-installation"
NO_DATABASE = {"detail": "database is not configured: DATABASE_URL is not set"}


def forge_token(key=FORGE_KEY, algorithm="RS256", kid="test-key", **claims):
    now = int(time.time())
    payload = {
        "iss": "forge/invocation-token",
        "aud": APP_ID,
        "app": {"id": APP_ID, "installationId": INSTALLATION_ID},
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
    }
    return jwt.encode(payload | claims, key, algorithm=algorithm, headers={"kid": kid} if kid else None)


AUTH = {"Authorization": f"Bearer {forge_token()}"}
SITE_AUTH = {"Authorization": f"Bearer {forge_token(aud=SITE_APP_ID, app={'id': SITE_APP_ID, 'installationId': INSTALLATION_ID})}"}


@pytest.fixture(autouse=True)
def forge_config(monkeypatch):
    monkeypatch.setattr(forge_auth, "settings", Settings(forge_installation_ids=(INSTALLATION_ID,)))
    monkeypatch.setattr(forge_auth, "jwks_client", SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=FORGE_KEY.public_key())))


def test_health_needs_no_token():
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize("expires_in", [3600, -5], ids=["valid", "expired-within-leeway"])
def test_valid_forge_token_passes(monkeypatch, expires_in):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    token = forge_token(exp=int(time.time()) + expires_in)
    response = client.get("/verdict/abc", headers={"Authorization": f"Bearer {token}"})
    assert response.json() == {"detail": "database is not configured: DATABASE_URL is not set"}


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        forge_token(),
        f"Bearer {forge_token(aud='ari:cloud:ecosystem::app/other')}",
        f"Bearer {forge_token(iss='someone-else')}",
        f"Bearer {forge_token(app={'id': 'ari:cloud:ecosystem::app/other', 'installationId': INSTALLATION_ID})}",
        f"Bearer {forge_token(app={'id': APP_ID, 'installationId': 'ari:cloud:ecosystem::installation/other'})}",
        SITE_AUTH["Authorization"],
        f"Bearer {forge_token(app=None)}",
        f"Bearer {forge_token(app='not-an-object')}",
        f"Bearer {forge_token(algorithm='RS512')}",
        f"Bearer {forge_token(kid=None)}",
        f"Bearer {forge_token(exp=int(time.time()) - 60)}",
        f"Bearer {forge_token(key=rsa.generate_private_key(public_exponent=65537, key_size=2048))}",
        "Bearer not-a-jwt",
    ],
    ids=[
        "missing",
        "no-bearer-scheme",
        "wrong-audience",
        "wrong-issuer",
        "wrong-app-id",
        "installation-not-allowed",
        "unknown-app",
        "missing-app",
        "app-not-object",
        "wrong-alg",
        "missing-kid",
        "expired",
        "bad-signature",
        "malformed",
    ],
)
def test_invalid_forge_token_returns_401(authorization):
    headers = {"Authorization": authorization} if authorization else {}
    responses = (
        client.get("/verdict/abc", headers=headers),
        client.post("/waiver", json={}, headers=headers),
        client.post("/verify-diff", json={}, headers=headers),
        client.post("/compile-adr", json={}, headers=headers),
        client.post("/contract", json={}, headers=headers),
        client.post("/a2a/json-rpc", json={}, headers=headers),
        client.get("/contract/PAY-2/latest", headers=headers),
        client.get("/runs", headers=headers),
        client.get("/compliance/summary", headers=headers),
    )
    for response in responses:
        assert (response.status_code, response.json()) == (401, {"detail": "invalid forge invocation token"})


def test_a2a_signed_stream_returns_final_message(monkeypatch):
    from app.a2a import sse_server

    api_base = f"https://api.atlassian.com/ex/jira/{uuid.uuid4()}"
    auth = forge_token(app={"id": APP_ID, "installationId": INSTALLATION_ID, "apiBaseUrl": api_base})

    async def build(params, token, conn, base):
        assert base == api_base
        assert params["message"]["parts"][0]["data"]["issue"]["fields"]["key"] == "PAY-2"
        assert token == "test-user-token"
        return "# PAY-2 contract"

    monkeypatch.setattr(sse_server, "contract_for_issue", build)
    monkeypatch.setitem(app.dependency_overrides, routes.get_conn, lambda: object())
    response = client.post(
        "/a2a/json-rpc",
        headers={"Authorization": f"Bearer {auth}", "x-forge-oauth-user": "test-user-token"},
        json={"jsonrpc": "2.0", "id": "demo", "method": "SendStreamingMessage",
              "params": {"message": {"parts": [{"data": {"issue": {"fields": {"key": "PAY-2"}}}}]}}},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    [event] = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert event["id"] == "demo"
    assert event["result"]["message"]["parts"] == [{"text": "# PAY-2 contract"}]


@pytest.mark.parametrize(
    "config",
    [Settings(forge_app_ids=(), forge_installation_ids=(INSTALLATION_ID,)), Settings(forge_installation_ids=())],
    ids=["no-app-id", "no-installations"],
)
def test_unconfigured_forge_auth_returns_503(monkeypatch, config):
    monkeypatch.setattr(forge_auth, "settings", config)
    response = client.get("/verdict/abc", headers=AUTH)
    assert (response.status_code, response.json()) == (503, {"detail": "forge authentication is not configured"})


def settings_from_env(**env):
    with pytest.MonkeyPatch.context() as patch:
        for name in ("FORGE_APP_ID", "FORGE_APP_IDS", "FORGE_ROUTE_SCOPES"):
            patch.delenv(name, raising=False)
        for name, value in env.items():
            patch.setenv(name, value)
        loaded = importlib.reload(config).Settings(forge_installation_ids=(INSTALLATION_ID,))
    importlib.reload(config)
    return loaded


def test_forge_app_ids_and_route_scopes_from_environment():
    loaded = settings_from_env(
        FORGE_APP_ID="ari:cloud:ecosystem::app/old",
        FORGE_APP_IDS=f"{APP_ID}, {SITE_APP_ID}",
        FORGE_ROUTE_SCOPES=f"{SITE_APP_ID}=/compile-adr; {APP_ID} = /verdict/{{commit_sha}};",
    )
    assert loaded.forge_app_ids == (APP_ID, SITE_APP_ID)
    assert loaded.forge_route_scopes == ((SITE_APP_ID, "/compile-adr"), (APP_ID, "/verdict/{commit_sha}"))


def test_old_single_forge_app_id_still_accepted(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    monkeypatch.setattr(forge_auth, "settings", settings_from_env(FORGE_APP_ID=SITE_APP_ID))
    assert client.get("/verdict/abc", headers=SITE_AUTH).json() == NO_DATABASE
    assert client.get("/verdict/abc", headers=AUTH).status_code == 401


def test_scoped_app_reaches_only_its_routes(monkeypatch):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    scoped = Settings(
        forge_app_ids=(APP_ID, SITE_APP_ID),
        forge_installation_ids=(INSTALLATION_ID,),
        forge_route_scopes=((SITE_APP_ID, "/compile-adr"),),
    )
    monkeypatch.setattr(forge_auth, "settings", scoped)
    payload = {"page_id": "1", "version": 1, "title": "ADR", "body_text": "text", "owner_account_id": "acct-1"}

    assert client.post("/compile-adr", json=payload, headers=SITE_AUTH).json() == NO_DATABASE
    for response in (client.get("/verdict/abc", headers=SITE_AUTH), client.post("/waiver", json={}, headers=SITE_AUTH)):
        assert (response.status_code, response.json()) == (403, {"detail": "route not allowed for this app"})
    assert client.get("/verdict/abc", headers=AUTH).json() == NO_DATABASE


INVALID_TOKEN = {"detail": "invalid forge invocation token"}


def install_token(environment, app_id=APP_ID):
    app = {"id": app_id, "installationId": "ari:cloud:ecosystem::installation/judge", "environment": {"type": environment}}
    return {"Authorization": f"Bearer {forge_token(aud=app_id, app=app)}"}


@pytest.mark.parametrize(
    "allow, headers, expected",
    [
        (True, install_token("PRODUCTION"), NO_DATABASE),
        (False, install_token("PRODUCTION"), INVALID_TOKEN),
        (True, install_token("DEVELOPMENT"), INVALID_TOKEN),
        (True, install_token("PRODUCTION", app_id="ari:cloud:ecosystem::app/other"), INVALID_TOKEN),
    ],
    ids=["production-allowed", "production-not-opted-in", "development", "wrong-app"],
)
def test_production_installs_skip_installation_allowlist(monkeypatch, allow, headers, expected):
    monkeypatch.setattr(routes, "settings", Settings(database_url=None))
    monkeypatch.setattr(forge_auth, "settings", Settings(forge_installation_ids=(INSTALLATION_ID,), forge_allow_production_installs=allow))
    assert client.get("/verdict/abc", headers=headers).json() == expected


def test_production_installs_keep_route_scopes(monkeypatch):
    scoped = Settings(
        forge_app_ids=(APP_ID, SITE_APP_ID),
        forge_installation_ids=(),
        forge_allow_production_installs=True,
        forge_route_scopes=((SITE_APP_ID, "/compile-adr"),),
    )
    monkeypatch.setattr(forge_auth, "settings", scoped)
    response = client.get("/verdict/abc", headers=install_token("PRODUCTION", app_id=SITE_APP_ID))
    assert (response.status_code, response.json()) == (403, {"detail": "route not allowed for this app"})


def test_unreachable_forge_signing_keys_return_503(monkeypatch):
    def unreachable(token):
        raise jwt.PyJWKClientConnectionError("timed out")

    monkeypatch.setattr(forge_auth, "jwks_client", SimpleNamespace(get_signing_key_from_jwt=unreachable))
    response = client.get("/verdict/abc", headers=AUTH)
    assert (response.status_code, response.json()) == (503, {"detail": "forge signing keys unavailable"})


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


DIFF = "--- a/services/checkout/python/app.py\n+++ b/services/checkout/python/app.py\n@@ -1 +1 @@\n-pass\n+cursor.execute(sql)\n"
RULES = [
    {"rule_id": "ADR-003-R1", "adr_page_id": "adr-3", "adr_version": 1, "tier": 1, "severity": "BLOCK", "rule": "Parameterized SQL only", "quote": "Parameterized SQL only"},
    {"rule_id": "ADR-005-R1", "adr_page_id": "adr-5", "adr_version": 1, "tier": 2, "severity": "BLOCK", "rule": "No sync payment calls", "quote": "never make a synchronous call"},
]
BLOCK = {"rule_id": "ADR-003-R1", "adr_page_id": "adr-3", "severity": "BLOCK", "file": "services/checkout/python/app.py", "line": 1, "message": "SQL built from a string"}
WARN = {**BLOCK, "adr_page_id": "adr-4", "severity": "WARN"}
UNCITED = {"rule_id": "ADR-005-R1", "adr_page_id": "adr-5", "severity": "BLOCK", "file": "services/checkout/python/app.py", "line": 1, "message": "sync call", "citation_valid": False}


@pytest.fixture
def db():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        for migration in sorted((Path(__file__).parents[1] / "migrations").glob("*.sql")):
            conn.execute(migration.read_text())
        yield conn


def insert_contract(db, issue_key, rules, age="0 seconds"):
    contract_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO preflight_contracts (contract_id, jira_issue_key, resolved_adr_ids, owner_map_json,"
        " governing_rules_json, contract_markdown, created_at) VALUES (%s, %s, %s, %s, %s, '', now() - %s::interval)",
        (contract_id, issue_key, [rule["adr_page_id"] for rule in rules], Jsonb({}), Jsonb(rules), age),
    )
    return contract_id


def fake_checks(monkeypatch, imports=(), schema=(), tier2=()):
    calls = {}

    def check_imports(diff, rules):
        calls["tier1"] = (diff, rules)
        return list(imports)

    async def evaluate(hunks, rules):
        calls["tier2"] = (hunks, rules)
        if isinstance(tier2, Exception):
            raise tier2
        return list(tier2)

    monkeypatch.setattr(diff_imports, "check", check_imports)
    monkeypatch.setattr(calls_schema, "check", lambda diff, rules: list(schema))
    monkeypatch.setattr(judge, "evaluate", evaluate)
    return calls


def post_verify(issue_key, commit_sha=None):
    payload = {"issue_key": issue_key, "source": "bitbucket_pr", "unified_diff": DIFF, "pr_id": "7", "commit_sha": commit_sha}
    response = client.post("/verify-diff", json=payload, headers=AUTH)
    assert response.status_code == 200
    return response.json()


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
@pytest.mark.parametrize(
    ("imports", "schema", "tier2", "status", "tier2_status", "violations", "needs_review"),
    [
        ([], [], [], "PASS", "OK", [], []),
        ([BLOCK], [], [], "BLOCKED", "OK", [BLOCK], []),
        ([], [WARN], [], "PASS", "OK", [WARN], []),
        ([], [WARN], [UNCITED], "NEEDS_REVIEW", "OK", [WARN], [UNCITED]),
        ([BLOCK], [], LLMUnavailable("groq: timeout; gemini: timeout"), "BLOCKED", "TIER2_UNAVAILABLE", [BLOCK], []),
        ([], [], LLMUnavailable("groq: timeout; gemini: timeout"), "PASS", "TIER2_UNAVAILABLE", [], []),
    ],
    ids=["pass", "blocked", "warn-only", "needs-review", "outage-tier1-block", "outage-alone"],
)
def test_verify_diff_status_and_run_row(db, monkeypatch, imports, schema, tier2, status, tier2_status, violations, needs_review):
    calls = fake_checks(monkeypatch, imports, schema, tier2)
    issue_key, commit_sha = f"TEST-{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    insert_contract(db, issue_key, [], age="1 minute")
    contract_id = insert_contract(db, issue_key, RULES)

    result = post_verify(issue_key, commit_sha)

    assert {key: result[key] for key in ("status", "tier2_status", "violations", "needs_review")} == {
        "status": status,
        "tier2_status": tier2_status,
        "violations": violations,
        "needs_review": needs_review,
    }
    assert calls == {"tier1": (DIFF, [RULES[0]]), "tier2": ([{"diff": DIFF}], [RULES[1]])}
    row = db.execute(
        "SELECT source, pr_id, jira_issue_key, commit_sha, status, violations_json, tier2_status, latency_ms, contract_id"
        " FROM verification_runs WHERE run_id = %s",
        (result["run_id"],),
    ).fetchone()
    assert row == ("bitbucket_pr", "7", issue_key, commit_sha, status, violations + needs_review, tier2_status, result["latency_ms"], uuid.UUID(contract_id))
    assert client.get(f"/verdict/{commit_sha}", headers=AUTH).json()["status"] == status


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_verify_diff_falls_back_to_compiled_adrs_without_contract(db, monkeypatch):
    calls = fake_checks(monkeypatch)
    adr_page_id = f"adr-{uuid.uuid4().hex[:8]}"
    rule = {**RULES[1], "adr_page_id": adr_page_id}
    db.execute(
        "INSERT INTO compiled_adrs (adr_page_id, confluence_version, title, owner_account_id, module_patterns,"
        " compiled_rules_json, raw_text_hash) VALUES (%s, 1, 'test', 'acct-1', %s, %s, 'hash')",
        (adr_page_id, ["services/**"], Jsonb({"rules": [rule]})),
    )
    try:
        result = post_verify(f"TEST-{uuid.uuid4().hex[:8]}")
    finally:
        db.execute("DELETE FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,))

    assert (result["status"], result["tier2_status"]) == ("PASS", "OK")
    assert rule in calls["tier2"][1]
    contract_id = db.execute("SELECT contract_id FROM verification_runs WHERE run_id = %s", (result["run_id"],)).fetchone()[0]
    assert contract_id is None


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_waivers_for_every_blocking_adr_override_the_run(db, monkeypatch):
    fake_checks(monkeypatch, imports=[BLOCK], schema=[WARN], tier2=[UNCITED])
    issue_key, commit_sha = f"TEST-{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    insert_contract(db, issue_key, RULES)
    run_id = post_verify(issue_key, commit_sha)["run_id"]

    first = client.post("/waiver", json={**WAIVER, "run_id": run_id, "adr_page_id": "adr-3"}, headers=AUTH)
    assert (first.status_code, first.json()["status"]) == (200, "BLOCKED")
    assert client.get(f"/verdict/{commit_sha}", headers=AUTH).json()["status"] == "BLOCKED"

    second = client.post("/waiver", json={**WAIVER, "run_id": run_id, "adr_page_id": "adr-5"}, headers=AUTH)
    assert (second.status_code, second.json()["status"], second.json()["chain_valid"]) == (200, "OVERRIDDEN", True)
    assert client.get(f"/verdict/{commit_sha}", headers=AUTH).json()["status"] == "OVERRIDDEN"


ADR_002 = (Path(__file__).parents[2] / "demo-repo/adrs/ADR-002-payment-idempotency.md").read_text()
TIER2_REPLY = {
    "rules": [
        {
            "rule": "Call verifyIdempotencyKey before creating, capturing or refunding a payment",
            "severity": "BLOCK",
            "quote": "Every payment handler must call verifyIdempotencyKey before creating, capturing or refunding a payment.",
            "module_patterns": ["services/payments/**"],
        },
        {
            "rule": "Return the stored result for a duplicate key",
            "severity": "BLOCK",
            "quote": "Handlers return the stored result for duplicate keys.",
            "module_patterns": ["services/rejected/**"],
        },
        {
            "rule": "Keep retries safe for clients",
            "severity": "WARN",
            "quote": "Retries are safe for clients.",
            "module_patterns": ["services/payments/api/**", "services/payments/**"],
        },
    ]
}


@pytest.fixture
def adr_page_id(db):
    adr_page_id = f"adr-{uuid.uuid4().hex[:8]}"
    yield adr_page_id
    db.execute("DELETE FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,))


def fake_llm(monkeypatch, reply):
    prompts = []

    async def generate_json(*, prompt, schema):
        prompts.append(prompt)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(routes, "GroqGeminiClient", lambda: SimpleNamespace(generate_json=generate_json))
    return prompts


def post_compile(page_id, body_text, version=1, **fields):
    payload = {"page_id": page_id, "version": version, "title": "ADR-002", "body_text": body_text, "owner_account_id": "acct-1"}
    return client.post("/compile-adr", json=payload | fields, headers=AUTH)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compile_adr_stores_rules_and_skips_unchanged_text(db, monkeypatch, adr_page_id):
    prompts = fake_llm(monkeypatch, TIER2_REPLY)
    compiled = {"status": "compiled", "tier1_count": 1, "tier2_count": 2, "rejected_quotes": 1}

    first = post_compile(adr_page_id, ADR_002)
    assert (first.status_code, first.json()) == (200, compiled)
    assert len(prompts) == 1 and ADR_002 in prompts[0]
    select = (
        "SELECT confluence_version, title, owner_account_id, module_patterns, compiled_rules_json, raw_text_hash"
        " FROM compiled_adrs WHERE adr_page_id = %s"
    )
    version, title, owner, module_patterns, compiled_rules, raw_text_hash = db.execute(select, (adr_page_id,)).fetchone()
    assert (version, title, owner, raw_text_hash) == (1, "ADR-002", "acct-1", hashlib.sha256(ADR_002.encode()).hexdigest())
    assert module_patterns == ["services/payments/**", "services/payments/api/**"]
    tier1, *tier2 = compiled_rules["rules"]
    assert tier1["kind"] == "required_call"
    assert tier1["call"] == "verifyIdempotencyKey"
    assert tier1["quote"] in ADR_002
    assert all(rule.keys() == GoverningRule.__required_keys__ for rule in tier2)
    kept = [TIER2_REPLY["rules"][0], TIER2_REPLY["rules"][2]]
    assert tier2 == [
        {"rule_id": f"{adr_page_id}-T2-R{index}", "adr_page_id": adr_page_id, "adr_version": 1, "tier": 2,
         "severity": rule["severity"], "rule": rule["rule"], "quote": rule["quote"]}
        for index, rule in enumerate(kept, 1)
    ]

    cached = post_compile(adr_page_id, ADR_002)
    assert (cached.status_code, cached.json()) == (200, {**compiled, "status": "cached", "rejected_quotes": 0})
    assert len(prompts) == 1

    changed_text = ADR_002 + "\nA later note.\n"
    changed = post_compile(adr_page_id, changed_text, version=2)
    assert (changed.status_code, changed.json()) == (200, compiled)
    assert len(prompts) == 2
    row = db.execute("SELECT confluence_version, raw_text_hash FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,)).fetchone()
    assert row == (2, hashlib.sha256(changed_text.encode()).hexdigest())


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compile_adr_without_llm_returns_503_and_writes_nothing(db, monkeypatch, adr_page_id):
    fake_llm(monkeypatch, LLMUnavailable("groq: timeout; gemini: timeout"))
    response = post_compile(adr_page_id, ADR_002)
    assert (response.status_code, response.json()) == (503, {"detail": "llm unavailable"})
    assert db.execute("SELECT 1 FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,)).fetchone() is None


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compiled_rules_reach_verify_diff_fallback(db, monkeypatch, adr_page_id):
    fake_llm(monkeypatch, TIER2_REPLY)
    assert post_compile(adr_page_id, ADR_002).status_code == 200
    calls = fake_checks(monkeypatch)

    result = post_verify(f"TEST-{uuid.uuid4().hex[:8]}")

    assert result["tier2_status"] == "OK"
    rule_ids = [rule["rule_id"] for rule in calls["tier2"][1] if rule["adr_page_id"] == adr_page_id]
    assert rule_ids == [f"{adr_page_id}-T2-R1", f"{adr_page_id}-T2-R2"]


CACHED = {"status": "cached", "tier1_count": 1, "tier2_count": 2, "rejected_quotes": 0}


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compile_adr_skips_an_older_version(db, monkeypatch, adr_page_id):
    prompts = fake_llm(monkeypatch, TIER2_REPLY)
    assert post_compile(adr_page_id, ADR_002, version=3).json()["status"] == "compiled"

    stale = post_compile(adr_page_id, ADR_002 + "\nAn older draft.\n", version=2)

    assert (stale.status_code, stale.json()) == (200, CACHED)
    assert len(prompts) == 1
    row = db.execute("SELECT confluence_version, raw_text_hash FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,)).fetchone()
    assert row == (3, hashlib.sha256(ADR_002.encode()).hexdigest())


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compile_adr_race_keeps_the_newer_version(db, monkeypatch, adr_page_id):
    newer = CompileADRRequest(page_id=adr_page_id, version=2, title="ADR-002", body_text=ADR_002 + "\nNewer.\n", owner_account_id="acct-1")
    older = newer.model_copy(update={"version": 1, "body_text": ADR_002})
    results = {}

    async def generate_json(*, prompt, schema):
        # The newer request compiles and commits while the older one waits on the model.
        if "newer" not in results:
            results["newer"] = None
            with psycopg.connect(os.environ["DATABASE_URL"]) as newer_conn:
                results["newer"] = await routes.compile_adr(newer, newer_conn)
        return TIER2_REPLY

    monkeypatch.setattr(routes, "GroqGeminiClient", lambda: SimpleNamespace(generate_json=generate_json))
    with psycopg.connect(os.environ["DATABASE_URL"]) as older_conn:
        results["older"] = asyncio.run(routes.compile_adr(older, older_conn))

    assert results["newer"].status == "compiled"
    assert results["older"].model_dump() == CACHED
    row = db.execute("SELECT confluence_version, raw_text_hash FROM compiled_adrs WHERE adr_page_id = %s", (adr_page_id,)).fetchone()
    assert row == (2, hashlib.sha256(newer.body_text.encode()).hexdigest())


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compile_adr_same_body_newer_version_advances_without_model(db, monkeypatch, adr_page_id):
    prompts = fake_llm(monkeypatch, TIER2_REPLY)
    post_compile(adr_page_id, ADR_002, version=1)
    select = "SELECT confluence_version, title, owner_account_id, compiled_rules_json, updated_at FROM compiled_adrs WHERE adr_page_id = %s"
    before = db.execute(select, (adr_page_id,)).fetchone()

    bumped = post_compile(adr_page_id, ADR_002, version=4, title="ADR-002 renamed", owner_account_id="acct-2")

    assert (bumped.status_code, bumped.json()) == (200, CACHED)
    assert len(prompts) == 1
    version, title, owner, compiled_rules, updated_at = db.execute(select, (adr_page_id,)).fetchone()
    assert (version, title, owner) == (4, "ADR-002 renamed", "acct-2")
    assert compiled_rules == {"rules": [{**rule, "adr_version": 4} for rule in before[3]["rules"]]}
    assert updated_at > before[4]


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compiled_required_call_rule_blocks_a_real_diff(db, monkeypatch, adr_page_id):
    fake_llm(monkeypatch, {"rules": []})
    assert post_compile(adr_page_id, ADR_002).json()["tier1_count"] == 1
    path = "services/payments/typescript/payments.ts"
    old = (Path(__file__).parents[2] / "demo-repo" / path).read_text()
    new = old.replace('  throw new Error("Synthetic payments implementation is pending");', "  return gateway.charge(orderId);")
    diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), f"a/{path}", f"b/{path}"))
    issue_key, commit_sha = f"TEST-{uuid.uuid4().hex[:8]}", uuid.uuid4().hex

    payload = {"issue_key": issue_key, "source": "bitbucket_pr", "unified_diff": diff, "commit_sha": commit_sha}
    result = client.post("/verify-diff", json=payload, headers=AUTH).json()

    assert (result["status"], result["tier2_status"], result["needs_review"]) == ("BLOCKED", "SKIPPED", [])
    assert result["violations"] == [
        {
            "rule_id": f"{adr_page_id}-T1-R1",
            "adr_page_id": adr_page_id,
            "severity": "BLOCK",
            "file": path,
            "line": 8,
            "message": "createPayment does not call verifyIdempotencyKey.",
            "quote": "The functions createPayment, capturePayment and refundPayment must call verifyIdempotencyKey(request.idempotencyKey) before any call to the payment gateway.",
        }
    ]
    assert client.get(f"/verdict/{commit_sha}", headers=AUTH).json()["status"] == "BLOCKED"


IDEMPOTENCY_RULE = {
    "rule_id": "adr-2-T1-R1",
    "adr_version": 1,
    "tier": 1,
    "severity": "BLOCK",
    "rule": "Call verifyIdempotencyKey before the payment gateway",
    "quote": "The functions createPayment, capturePayment and refundPayment must call verifyIdempotencyKey(request.idempotencyKey) before any call to the payment gateway.",
    "kind": "required_call",
    "functions": ["createPayment", "capturePayment", "refundPayment"],
    "call": "verifyIdempotencyKey",
    "paths": ["services/payments/**"],
}
RETRIES_RULE = {
    "rule_id": "adr-2-T2-R1",
    "adr_version": 1,
    "tier": 2,
    "severity": "WARN",
    "rule": "Keep retries safe for clients",
    "quote": "Retries are safe for clients.",
}
SQL_RULE = {
    "rule_id": "adr-3-T2-R1",
    "adr_version": 2,
    "tier": 2,
    "severity": "BLOCK",
    "rule": "Pass SQL values as parameters",
    "quote": "SQL statements must be parameterized and must never be built by string interpolation or concatenation of request data.",
}
OWNER = {"account_id": "acct-2", "display_name": "Priya Raman", "team": "Payments Platform"}


@pytest.fixture
def compiled_page(db):
    page_ids = []

    def insert(version, rules):
        page_id = f"adr-{uuid.uuid4().hex[:8]}"
        page_ids.append(page_id)
        db.execute(
            "INSERT INTO compiled_adrs (adr_page_id, confluence_version, title, owner_account_id, module_patterns,"
            " compiled_rules_json, raw_text_hash) VALUES (%s, %s, 'title', 'acct-1', %s, %s, 'hash')",
            (page_id, version, [], Jsonb({"rules": [{**rule, "adr_page_id": page_id} for rule in rules]})),
        )
        return page_id

    yield insert
    db.execute("DELETE FROM compiled_adrs WHERE adr_page_id = ANY(%s)", (page_ids,))


def adr_page(page_id, title, version=1):
    return {"page_id": page_id, "title": title, "version": version, "url": f"https://example.atlassian.net/wiki/pages/{page_id}"}


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_contract_snapshots_compiled_rules_and_lists_uncompiled_pages(db, compiled_page):
    payments, sql = compiled_page(3, [IDEMPOTENCY_RULE, RETRIES_RULE]), compiled_page(5, [SQL_RULE])
    draft = f"adr-{uuid.uuid4().hex[:8]}"
    issue_key = f"TEST-{uuid.uuid4().hex[:8]}"
    payload = {
        "issue_key": issue_key,
        "epic_key": "PAY-1",
        "adr_pages": [
            adr_page(payments, "ADR-002: Every payment handler checks an idempotency key"),
            adr_page(sql, "ADR-003: All SQL uses parameterized queries"),
            adr_page(draft, "ADR-006: Draft retry budget", version=2),
            adr_page(payments, "ADR-002: Every payment handler checks an idempotency key"),
        ],
        "owner_map": {payments: OWNER},
    }

    response = client.post("/contract", json=payload, headers=AUTH)

    assert response.status_code == 200
    contract = response.json()
    assert contract["governing_rules"] == [
        {**IDEMPOTENCY_RULE, "adr_page_id": payments, "adr_version": 3},
        {**RETRIES_RULE, "adr_page_id": payments, "adr_version": 3},
        {**SQL_RULE, "adr_page_id": sql, "adr_version": 5},
    ]
    assert contract["owners"] == [{"adr_page_id": payments, **OWNER}]
    markdown = contract["contract_markdown"]
    for text in (
        f"# Pre-flight contract for {issue_key}",
        "## ADR-002: Every payment handler checks an idempotency key",
        f"[Open in Confluence](https://example.atlassian.net/wiki/pages/{payments}) · Owner: Priya Raman (Payments Platform) · Version 3",
        "## ADR-003: All SQL uses parameterized queries",
        "Owner: not listed · Version 5",
        f"> {IDEMPOTENCY_RULE['quote']}",
        f"> {RETRIES_RULE['quote']}",
        f"> {SQL_RULE['quote']}",
        f"## Not yet compiled\n\n- [ADR-006: Draft retry budget](https://example.atlassian.net/wiki/pages/{draft}), version 2",
    ):
        assert text in markdown
    assert markdown.endswith(
        "## Before you open a PR\n\n"
        "- [ ] Call verifyIdempotencyKey before the payment gateway (ADR-002: Every payment handler checks an idempotency key)\n"
        "- [ ] Pass SQL values as parameters (ADR-003: All SQL uses parameterized queries)\n"
    )
    assert markdown.count("## ADR-002") == 1
    row = db.execute(
        "SELECT jira_issue_key, epic_key, resolved_adr_ids, owner_map_json, governing_rules_json, contract_markdown"
        " FROM preflight_contracts WHERE contract_id = %s",
        (contract["contract_id"],),
    ).fetchone()
    assert row == (issue_key, "PAY-1", [payments, sql, draft], {payments: OWNER}, contract["governing_rules"], markdown)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_contract_shows_one_item_per_cited_sentence_but_keeps_every_rule(db, compiled_page):
    tier2 = {**IDEMPOTENCY_RULE, "rule_id": "adr-2-T2-R9", "tier": 2, "rule": "Check the idempotency key first"}
    page_id = compiled_page(3, [IDEMPOTENCY_RULE, tier2, RETRIES_RULE])
    payload = {"issue_key": f"TEST-{uuid.uuid4().hex[:8]}", "adr_pages": [adr_page(page_id, "ADR-002")], "owner_map": {}}

    contract = client.post("/contract", json=payload, headers=AUTH).json()

    assert [rule["rule_id"] for rule in contract["governing_rules"]] == ["adr-2-T1-R1", "adr-2-T2-R9", "adr-2-T2-R1"]
    markdown = contract["contract_markdown"]
    assert markdown.count(f"> {IDEMPOTENCY_RULE['quote']}") == 1
    assert "Check the idempotency key first" not in markdown
    assert markdown.endswith("## Before you open a PR\n\n- [ ] Call verifyIdempotencyKey before the payment gateway (ADR-002)\n")


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_verify_diff_uses_the_contract_snapshot_after_a_recompile(db, monkeypatch, compiled_page):
    page_id = compiled_page(3, [IDEMPOTENCY_RULE, RETRIES_RULE])
    issue_key = f"TEST-{uuid.uuid4().hex[:8]}"
    payload = {"issue_key": issue_key, "adr_pages": [adr_page(page_id, "ADR-002")], "owner_map": {}}
    contract = client.post("/contract", json=payload, headers=AUTH).json()

    fake_llm(monkeypatch, TIER2_REPLY)
    assert post_compile(page_id, ADR_002, version=4).json()["status"] == "compiled"
    recompiled = db.execute("SELECT compiled_rules_json FROM compiled_adrs WHERE adr_page_id = %s", (page_id,)).fetchone()[0]
    assert recompiled["rules"] != contract["governing_rules"]
    stored = db.execute("SELECT governing_rules_json FROM preflight_contracts WHERE contract_id = %s", (contract["contract_id"],)).fetchone()[0]
    assert stored == contract["governing_rules"]

    calls = fake_checks(monkeypatch)
    result = post_verify(issue_key)
    run_contract = db.execute("SELECT contract_id FROM verification_runs WHERE run_id = %s", (result["run_id"],)).fetchone()[0]
    assert run_contract == uuid.UUID(contract["contract_id"])
    assert calls["tier1"][1] == [contract["governing_rules"][0]]
    assert calls["tier2"][1] == [contract["governing_rules"][1]]


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_latest_contract_wins_and_missing_contract_is_404(db):
    issue_key = f"TEST-{uuid.uuid4().hex[:8]}"
    page = adr_page(f"adr-{uuid.uuid4().hex[:8]}", "ADR-006: Draft retry budget")
    payload = {"issue_key": issue_key, "adr_pages": [page], "owner_map": {}}
    client.post("/contract", json=payload, headers=AUTH)
    newer = client.post("/contract", json={**payload, "epic_key": "PAY-1", "owner_map": {page["page_id"]: OWNER}}, headers=AUTH).json()

    latest = client.get(f"/contract/{issue_key}/latest", headers=AUTH).json()

    assert latest.pop("created_at")
    assert latest == {**newer, "issue_key": issue_key, "epic_key": "PAY-1"}
    missing = client.get(f"/contract/TEST-{uuid.uuid4().hex[:8]}/latest", headers=AUTH)
    assert (missing.status_code, missing.json()) == (404, {"detail": "no contract for issue"})


@pytest.fixture
def isolated_conn(db):
    """One transaction, with every run and waiver deleted, that the routes use and that is rolled back afterwards."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            conn.execute("DELETE FROM waiver_audit_log")
            conn.execute("DELETE FROM verification_runs")
            app.dependency_overrides[routes.get_conn] = lambda: conn
            yield conn
        finally:
            app.dependency_overrides.pop(routes.get_conn, None)
            conn.rollback()


def seed_run(conn, status, source, issue_key, age, findings=(), tier2_status="OK", latency_ms=100):
    run_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO verification_runs (run_id, source, jira_issue_key, status, violations_json, tier2_status,"
        " latency_ms, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, now() - %s::interval)",
        (run_id, source, issue_key, status, Jsonb(list(findings)), tier2_status, latency_ms, age),
    )
    return run_id


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_runs_filter_limit_and_order(isolated_conn):
    runs = [
        seed_run(isolated_conn, "BLOCKED", "bitbucket_pr", "PAY-2", "1 minute", [BLOCK, WARN, UNCITED]),
        seed_run(isolated_conn, "PASS", "mcp_ide", "PAY-2", "2 minutes"),
        seed_run(isolated_conn, "NEEDS_REVIEW", "bitbucket_pr", "PAY-3", "3 minutes", [UNCITED]),
        seed_run(isolated_conn, "PASS", "judge_sim", "PAY-3", "4 minutes"),
    ]

    def run_ids(query=""):
        response = client.get(f"/runs{query}", headers=AUTH)
        assert response.status_code == 200
        return [run["run_id"] for run in response.json()]

    first = client.get("/runs?limit=1", headers=AUTH).json()[0]
    assert first.pop("created_at")
    assert first == {
        "run_id": runs[0],
        "source": "bitbucket_pr",
        "pr_id": None,
        "jira_issue_key": "PAY-2",
        "commit_sha": None,
        "status": "BLOCKED",
        "tier2_status": "OK",
        "latency_ms": 100,
        "violation_count": 2,
        "blocking_adr_page_ids": ["adr-3"],
    }
    assert run_ids() == runs
    assert run_ids("?limit=2") == runs[:2]
    assert run_ids("?status=PASS") == [runs[1], runs[3]]
    assert run_ids("?source=bitbucket_pr") == [runs[0], runs[2]]
    assert run_ids("?issue_key=PAY-3") == [runs[2], runs[3]]
    assert run_ids("?status=PASS&issue_key=PAY-3") == [runs[3]]
    for query in ("?status=FAILED", "?source=cli", "?limit=0", "?limit=101"):
        assert client.get(f"/runs{query}", headers=AUTH).status_code == 422


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_compliance_summary_over_the_window(isolated_conn):
    titled, untitled = f"adr-{uuid.uuid4().hex[:8]}", f"adr-{uuid.uuid4().hex[:8]}"
    isolated_conn.execute(
        "INSERT INTO compiled_adrs (adr_page_id, confluence_version, title, owner_account_id, module_patterns,"
        " compiled_rules_json, raw_text_hash) VALUES (%s, 1, 'ADR-002: Idempotency keys', 'acct-1', '{}', %s, 'hash')",
        (titled, Jsonb({"rules": []})),
    )

    def block(page, rule_id, **fields):
        return {"rule_id": rule_id, "adr_page_id": page, "severity": "BLOCK", **fields}

    blocked = seed_run(isolated_conn, "BLOCKED", "bitbucket_pr", "PAY-2", "1 hour", [block(titled, "R1"), block(titled, "R2"), {**WARN, "adr_page_id": untitled}], latency_ms=100)
    seed_run(isolated_conn, "BLOCKED", "mcp_ide", "PAY-2", "1 day", [block(titled, "R1"), block(untitled, "R3")], latency_ms=200)
    seed_run(isolated_conn, "NEEDS_REVIEW", "bitbucket_pr", "PAY-3", "2 days", [block(untitled, "R3", citation_valid=False)], latency_ms=300)
    seed_run(isolated_conn, "PASS", "judge_sim", "PAY-3", "6 days", tier2_status="TIER2_UNAVAILABLE", latency_ms=400)
    seed_run(isolated_conn, "BLOCKED", "bitbucket_pr", "PAY-4", "10 days", [block(untitled, "R3")] * 3, latency_ms=9000)
    append_waiver(isolated_conn, blocked, titled, "acct-1", "approved exception")

    summary = client.get("/compliance/summary", headers=AUTH).json()

    assert summary == {
        "days": 7,
        "total_runs": 4,
        "by_status": {"PASS": 1, "BLOCKED": 2, "NEEDS_REVIEW": 1, "OVERRIDDEN": 0},
        "by_source": {"mcp_ide": 1, "bitbucket_pr": 2, "judge_sim": 1},
        "needs_review_rate": 0.25,
        "tier2_unavailable_rate": 0.25,
        "latency_p50_ms": 250.0,
        "latency_p95_ms": pytest.approx(385.0),
        "top_adr_pages": [
            {"adr_page_id": titled, "title": "ADR-002: Idempotency keys", "block_findings": 3},
            {"adr_page_id": untitled, "title": None, "block_findings": 1},
        ],
        "top_rules": [
            {"rule_id": "R1", "adr_page_id": titled, "block_findings": 2},
            {"rule_id": "R2", "adr_page_id": titled, "block_findings": 1},
            {"rule_id": "R3", "adr_page_id": untitled, "block_findings": 1},
        ],
        "waiver_count": 1,
        "chain_valid": True,
    }
    wider = client.get("/compliance/summary?days=30", headers=AUTH).json()
    assert (wider["total_runs"], wider["top_adr_pages"][0]) == (5, {"adr_page_id": untitled, "title": None, "block_findings": 4})
    for query in ("?days=0", "?days=91"):
        assert client.get(f"/compliance/summary{query}", headers=AUTH).status_code == 422


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_verify_diff_rejects_a_diff_it_cannot_check():
    payload = {"issue_key": "TEST-1", "source": "judge_sim", "unified_diff": "--- /dev/null\n+++ b/a.ts\n@@\n+gateway.charge(request)"}
    response = client.post("/verify-diff", json=payload, headers=AUTH)
    assert response.status_code == 422
    assert response.json()["detail"].startswith("invalid unified diff: ")
