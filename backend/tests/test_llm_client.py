import json

import httpx
import pytest
import respx

from app.core.config import Settings
from app.llm.client import GEMINI_URL, GROQ_URL, GroqGeminiClient, LLMUnavailable

pytestmark = pytest.mark.asyncio

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
SETTINGS = Settings(groq_api_key="groq-key", gemini_api_key="gemini-key", groq_model="g", gemini_model="m")
GEMINI = GEMINI_URL.format(model="m")


def groq_reply(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def gemini_reply(content):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": content}]}}]})


@respx.mock
async def test_groq_success():
    respx.post(GROQ_URL).mock(return_value=groq_reply('{"ok": true}'))
    gemini = respx.post(GEMINI).mock(return_value=gemini_reply('{"ok": false}'))
    client = GroqGeminiClient(SETTINGS)

    assert await client.generate_json(prompt="p", schema=SCHEMA) == {"ok": True}
    assert (client.last_provider, client.last_attempts) == ("groq", 1)
    assert not gemini.called


@respx.mock
async def test_gpt_oss_requests_low_reasoning_effort():
    groq = respx.post(GROQ_URL).mock(return_value=groq_reply('{"ok": true}'))
    gpt_oss = Settings(groq_api_key="groq-key", gemini_api_key="gemini-key", groq_model="openai/gpt-oss-120b", gemini_model="m")

    await GroqGeminiClient(gpt_oss).generate_json(prompt="p", schema=SCHEMA)
    await GroqGeminiClient(SETTINGS).generate_json(prompt="p", schema=SCHEMA)

    first, second = (json.loads(call.request.content) for call in groq.calls)
    assert first["reasoning_effort"] == "low"
    assert "reasoning_effort" not in second


@respx.mock
async def test_groq_timeout_falls_back_to_gemini():
    respx.post(GROQ_URL).mock(side_effect=httpx.ReadTimeout("slow"))
    respx.post(GEMINI).mock(return_value=gemini_reply('{"ok": false}'))
    client = GroqGeminiClient(SETTINGS)

    assert await client.generate_json(prompt="p", schema=SCHEMA) == {"ok": False}
    assert (client.last_provider, client.last_attempts) == ("gemini", 2)


@respx.mock
async def test_groq_invalid_json_retries_once_then_falls_back():
    groq = respx.post(GROQ_URL).mock(side_effect=[groq_reply("not json"), groq_reply('{"ok": "yes"}')])
    respx.post(GEMINI).mock(return_value=gemini_reply('{"ok": true}'))
    client = GroqGeminiClient(SETTINGS)

    assert await client.generate_json(prompt="p", schema=SCHEMA) == {"ok": True}
    assert groq.call_count == 2
    assert (client.last_provider, client.last_attempts) == ("gemini", 3)


@respx.mock
async def test_both_providers_failing_raises_llm_unavailable():
    respx.post(GROQ_URL).mock(return_value=httpx.Response(401, json={"error": {"message": "bad key groq-key"}}))
    respx.post(GEMINI).mock(side_effect=httpx.ConnectError("down"))
    client = GroqGeminiClient(SETTINGS)

    with pytest.raises(LLMUnavailable) as exc_info:
        await client.generate_json(prompt="p", schema=SCHEMA)
    assert str(exc_info.value) == "groq: HTTP 401 bad key [REDACTED]; gemini: ConnectError"
    assert client.last_provider is None
