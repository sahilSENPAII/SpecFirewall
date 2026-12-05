"""Provider interface for Groq-primary and Gemini-fallback calls."""

import json
import time
from typing import Any, Protocol

import httpx
import jsonschema

from app.core.config import Settings, settings as default_settings

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class StructuredLLMClient(Protocol):
    async def generate_json(self, *, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Return schema-conforming JSON or raise a provider error."""
        ...


class LLMUnavailable(RuntimeError):
    """Raised when all configured semantic-judge providers are unavailable."""


class GroqGeminiClient:
    """Groq first, Gemini fallback; last_provider, last_attempts and last_latency_ms describe the last call."""

    def __init__(self, settings: Settings = default_settings, timeout: float = 8.0) -> None:
        self.settings = settings
        self.timeout = timeout
        self.last_provider: str | None = None
        self.last_attempts = 0
        self.last_latency_ms = 0

    async def generate_json(self, *, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        text = f"{prompt}\n\nRespond only with a JSON object matching this JSON schema:\n{json.dumps(schema)}"
        providers = [
            ("groq", self.settings.groq_api_key, self._groq),
            ("gemini", self.settings.gemini_api_key, self._gemini),
        ]
        self.last_provider = None
        self.last_attempts = 0
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as http:
                for name, key, call in providers:
                    if not key:
                        continue
                    for _ in range(2):
                        self.last_attempts += 1
                        try:
                            data = json.loads(await call(http, key, text))
                            jsonschema.validate(data, schema)
                        except (ValueError, TypeError, jsonschema.ValidationError):
                            continue
                        except (httpx.HTTPError, KeyError, IndexError):
                            break
                        self.last_provider = name
                        return data
            raise LLMUnavailable("Groq and Gemini both failed")
        finally:
            self.last_latency_ms = round((time.perf_counter() - start) * 1000)

    async def _groq(self, http: httpx.AsyncClient, key: str, text: str) -> str:
        response = await http.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": self.settings.groq_model,
                "messages": [{"role": "user", "content": text}],
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    async def _gemini(self, http: httpx.AsyncClient, key: str, text: str) -> str:
        response = await http.post(
            GEMINI_URL.format(model=self.settings.gemini_model),
            headers={"x-goog-api-key": key},
            json={
                "contents": [{"parts": [{"text": text}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]
