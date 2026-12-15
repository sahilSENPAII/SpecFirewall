"""Forge-authenticated A2A request and SSE response handling."""

import json
import os
import re
from uuid import uuid4

import httpx
from fastapi import Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.a2a.contract_builder import build_contract
from app.a2a.owners import resolve_owners
from app.schemas import ContractRequest


async def contract_for_issue(params, token, conn, api_base):
    parts = params.get("message", {}).get("parts", [])
    key = next((part["data"]["issue"]["fields"].get("key") for part in parts
                if isinstance(part.get("data"), dict) and "issue" in part["data"]), None)
    site = os.getenv("A2A_JIRA_SITE", "")
    if not token or not re.fullmatch(r"[a-z0-9-]+\.atlassian\.net", site):
        return "The agent requires a configured Jira site and user authorization."
    if not isinstance(key, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9]\d*", key):
        return "Open a Jira work item and invoke SpecFirewall from that issue."
    origin = f"https://{site}"
    # A connector invocation may lack a product-specific API base. Resolve the
    # configured site without credentials and never use a returned URL as a host.
    gateway = re.fullmatch(
        r"https://api\.atlassian\.com/ex/(?:jira|confluence)/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/?",
        api_base if isinstance(api_base, str) else "",
    )
    if gateway:
        cloud_id = gateway[1]
    else:
        async with httpx.AsyncClient(timeout=5) as public:
            try:
                response = await public.get(f"{origin}/_edge/tenant_info")
                response.raise_for_status()
                cloud_id = response.json().get("cloudId")
            except (httpx.HTTPError, ValueError, AttributeError):
                return "Could not resolve the configured Jira site. Check A2A_JIRA_SITE and retry."
        if not isinstance(cloud_id, str) or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", cloud_id):
            return "The configured Jira site returned an invalid cloud ID."
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=8) as http:
        async def read(path, **query):
            product = "confluence" if path.startswith("/wiki/") else "jira"
            response = await http.get(f"https://api.atlassian.com/ex/{product}/{cloud_id}{path}", params=query)
            response.raise_for_status()
            return response.json()

        issue = await read(f"/rest/api/3/issue/{key}", fields="parent")
        parent = ((issue.get("fields") or {}).get("parent") or {}).get("key")
        pages = {}
        accounts = {}
        for issue_key in dict.fromkeys(filter(None, (key, parent))):
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9]\d*", issue_key):
                continue
            for link in await read(f"/rest/api/3/issue/{issue_key}/remotelink"):
                url = link.get("object", {}).get("url", "")
                match = re.fullmatch(re.escape(origin) + r"/wiki/(?:spaces/[^/]+/pages/(\d+)(?:/[^?#]*)?|pages/viewpage\.action\?pageId=(\d+))", url)
                if not match:
                    continue
                page_id = match[1] or match[2]
                if page_id in pages:
                    continue
                try:
                    page = await read(f"/wiki/api/v2/pages/{page_id}")
                    labels = await read(f"/wiki/api/v2/pages/{page_id}/labels", limit=250)
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code in (403, 404):
                        continue
                    raise
                if page["status"] == "current" and any(label["name"] == "adr" for label in labels["results"]):
                    pages[page_id] = dict(page_id=page_id, title=page["title"], version=page["version"]["number"], url=url)
                    account = page.get("ownerId") or page.get("authorId")
                    if isinstance(account, str) and account.strip():
                        accounts[page_id] = account
        owners = await resolve_owners(http, cloud_id, conn, key, parent, accounts)
    if not pages:
        return f"No accessible ADR pages are linked to {key} or its parent."
    payload = ContractRequest(issue_key=key, epic_key=parent, adr_pages=list(pages.values()), owner_map=owners)
    contract = await run_in_threadpool(build_contract, conn, payload)
    await run_in_threadpool(conn.commit)
    return contract.contract_markdown


async def handle(request: Request, conn):
    try:
        body = await request.json()
    except ValueError:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
    envelope = {"jsonrpc": "2.0", "id": body.get("id")}
    method = body.get("method")
    if method == "GetTask":
        return {**envelope, "error": {"code": -32001, "message": "Task not found"}}
    if method not in ("SendMessage", "SendStreamingMessage"):
        return {**envelope, "error": {"code": -32601, "message": "Method not found"}}

    async def result():
        try:
            message = await contract_for_issue(
                body.get("params", {}), request.headers.get("x-forge-oauth-user"), conn,
                getattr(request.state, "forge_api_base", None),
            )
        except httpx.HTTPStatusError as exc:
            product = "Confluence" if exc.request.url.path.startswith("/ex/confluence/") else "Jira"
            message = f"{product} lookup failed (HTTP {exc.response.status_code}). Check access and retry."
        except (httpx.HTTPError, KeyError, TypeError, AttributeError, ValueError):
            message = "SpecFirewall could not resolve the issue and its ADRs. Check access and try again."
        return {**envelope, "result": {"message": {
            "messageId": str(uuid4()), "role": "ROLE_AGENT", "parts": [{"text": message}],
        }}}

    if method == "SendStreamingMessage":
        async def events():
            yield ": resolving ADRs\n\n"
            yield f"data: {json.dumps(await result())}\n\n"
        return StreamingResponse(events(), media_type="text/event-stream")
    return await result()
