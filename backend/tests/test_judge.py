"""Exercise the real judge and verdict selection without a database or provider."""

import json
from unittest.mock import AsyncMock, Mock

import jsonschema
import pytest

from app.ast_engine import orchestrator
from app.llm import judge
from app.llm.client import LLMUnavailable
from app.schemas import VerifyDiffRequest

DIFF = """--- a/a.py
+++ b/a.py
@@ -5,2 +5,2 @@
 context()
-old()
+charge()
--- a/b.py
+++ b/b.py
@@ -0,0 +1 @@
+other()
"""
RULE = {
    "rule_id": "42-T2-R1", "adr_page_id": "42", "tier": 2, "severity": "BLOCK",
    "quote": "Always use `safe`.", "rule": "Use safe.",
}
ITEM = {"rule_id": RULE["rule_id"], "quote": RULE["quote"], "file": "a.py", "line": 6, "message": "Unsafe call."}
REQUEST = VerifyDiffRequest(issue_key="PAY-2", source="judge_sim", unified_diff=DIFF)
pytestmark = pytest.mark.asyncio


@pytest.fixture
def model(monkeypatch):
    generate = AsyncMock()
    monkeypatch.setattr(judge.GroqGeminiClient, "generate_json", generate)
    monkeypatch.setattr(orchestrator, "_load_rules", lambda *_: (None, [RULE]))
    return generate


@pytest.mark.parametrize("change", [
    {"quote": "Always use safe."}, {"quote": "Always use `safe`. "}, {"quote": ""},
    {"line": 5}, {"line": 7}, {"file": "b.py"}, {"rule_id": "invented"},
])
async def test_invalid_citations_go_to_review(model, change):
    model.return_value = {"findings": [{**ITEM, **change}]}
    result = await orchestrator.verify_diff(Mock(), REQUEST)
    assert result.status == "NEEDS_REVIEW"
    assert not result.violations
    assert result.needs_review[0]["citation_valid"] is False


async def test_missing_quote_is_reviewable(model):
    model.return_value = {"findings": [{k: v for k, v in ITEM.items() if k != "quote"}]}
    jsonschema.validate(model.return_value, judge.SCHEMA)
    assert (await orchestrator.verify_diff(Mock(), REQUEST)).status == "NEEDS_REVIEW"


@pytest.mark.parametrize("severity,expected", [("BLOCK", "BLOCKED"), ("WARN", "PASS")])
async def test_severity_from_snapshot(model, monkeypatch, severity, expected):
    monkeypatch.setattr(orchestrator, "_load_rules", lambda *_: (None, [{**RULE, "severity": severity}]))
    model.return_value = {"findings": [ITEM]}
    result = await orchestrator.verify_diff(Mock(), REQUEST)
    assert result.status == expected
    assert result.violations == [{**ITEM, "severity": severity, "adr_page_id": "42", "citation_valid": True}]
    assert "old()" not in model.call_args.kwargs["prompt"]


@pytest.mark.parametrize("blocked", [True, False])
async def test_outage_preserves_tier1(model, monkeypatch, blocked):
    model.side_effect = LLMUnavailable("offline")
    monkeypatch.setattr(orchestrator.calls_schema, "check", lambda *_: [{"severity": "BLOCK"}] if blocked else [])
    result = await orchestrator.verify_diff(Mock(), REQUEST)
    assert result.status == ("BLOCKED" if blocked else "PASS")
    assert result.tier2_status == "TIER2_UNAVAILABLE"


async def test_skip_empty_input_and_deletions(model):
    assert await judge.judge_diff(DIFF, []) == []
    assert await judge.judge_diff("--- a/x\n+++ /dev/null\n@@ -1 +0,0 @@\n-old()", [RULE]) == []
    model.assert_not_awaited()


async def test_compact_input_preserves_scope_and_exact_evidence(model):
    quote = "Use ‘safe’  exactly.\nDo not skip."
    rule = {**RULE, "quote": quote, "rule": quote, "module_patterns": ["**/*.py"]}
    model.return_value = {"findings": [{**ITEM, "quote": quote}]}
    result = await judge.judge_diff(DIFF, [rule])
    prompt = model.call_args.kwargs["prompt"]
    data = json.loads(prompt.removeprefix(judge.PROMPT))
    assert data["rules"] == [{"rule_id": rule["rule_id"], "quote": quote, "module_patterns": ["**/*.py"]}]
    assert any(line.startswith("+6:") for line in data["hunks"][0]["lines"])
    assert len(prompt.encode()) < len((judge.PROMPT + json.dumps({**data, "rules": [rule]})).encode())
    assert result[0]["citation_valid"] is True
    assert result[0]["adr_page_id"] == rule["adr_page_id"]


async def test_distinct_interpretations_share_no_authority(model):
    other = {**RULE, "rule_id": "other", "rule": "A different rule", "severity": "WARN"}
    model.return_value = {"findings": [ITEM, {**ITEM, "rule_id": "other"}]}
    result = await judge.judge_diff(DIFF, [RULE, other])
    prompt = model.call_args.kwargs["prompt"]
    data = json.loads(prompt.removeprefix(judge.PROMPT))
    assert data["rules"] == [{k: r[k] for k in ("rule_id", "quote", "rule")} for r in (RULE, other)]
    assert [item["severity"] for item in result] == ["BLOCK", "WARN"]


async def test_slow_call_logs_metrics_without_patch_or_quote(monkeypatch, caplog):
    async def slow(self, **kwargs):
        self.last_latency_ms, self.last_provider, self.last_attempts = 2000, "groq", 1
        return {"findings": [ITEM]}

    monkeypatch.setattr(judge.GroqGeminiClient, "generate_json", slow)
    await judge.judge_diff(DIFF, [RULE])
    assert "provider=groq attempts=1 model_call_ms=2000" in caplog.text
    assert "charge()" not in caplog.text and RULE["quote"] not in caplog.text
