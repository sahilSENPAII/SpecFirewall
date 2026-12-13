"""Exercise Jira and Confluence routing without external requests."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import respx

from app.a2a import sse_server


CLOUD = "12345678-1234-1234-1234-123456789012"
JIRA = f"https://api.atlassian.com/ex/jira/{CLOUD}"
WIKI = f"https://api.atlassian.com/ex/confluence/{CLOUD}/wiki/api/v2/pages/123"
PARAMS = {"message": {"parts": [{"data": {"issue": {"fields": {"key": "PAY-5"}}}}]}}


@pytest.mark.parametrize("base", [None, "https://example.org", JIRA + "/../other"])
def test_missing_or_invalid_gateway_never_sends_token(monkeypatch, base):
    monkeypatch.setenv("A2A_JIRA_SITE", "example.atlassian.net")
    with respx.mock as requests:
        result = asyncio.run(sse_server.contract_for_issue(PARAMS, "test", None, base))
        assert "Jira API base" in result
        assert not requests.calls


def test_parent_contract_uses_one_tenant_for_both_products(monkeypatch):
    monkeypatch.setenv("A2A_JIRA_SITE", "example.atlassian.net")
    build = Mock(return_value=SimpleNamespace(contract_markdown="contract"))
    monkeypatch.setattr(sse_server, "build_contract", build)
    conn = Mock()
    with respx.mock as requests:
        issues = JIRA + "/rest/api/3/issue"
        requests.get(issues + "/PAY-5").respond(json={"fields": {"parent": {"key": "PAY-1"}}})
        requests.get(issues + "/PAY-5/remotelink").respond(json=[])
        link = "https://example.atlassian.net/wiki/pages/viewpage.action?pageId=123"
        requests.get(issues + "/PAY-1/remotelink").respond(json=[{"object": {"url": link}}])
        requests.get(WIKI).respond(json={"title": "ADR-002", "version": {"number": 1}, "status": "current"})
        requests.get(WIKI + "/labels").respond(json={"results": [{"name": "adr"}]})
        assert asyncio.run(sse_server.contract_for_issue(PARAMS, "test", conn, JIRA)) == "contract"
        assert all(call.request.headers["Authorization"] == "Bearer test" for call in requests.calls)
    assert build.call_args.args[1].adr_pages[0].page_id == "123"
    conn.commit.assert_called_once()
