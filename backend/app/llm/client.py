"""Provider interface for Groq-primary and Gemini-fallback calls."""

from typing import Any, Protocol


class StructuredLLMClient(Protocol):
    async def generate_json(self, *, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Return schema-conforming JSON or raise a provider error."""
        ...


class LLMUnavailable(RuntimeError):
    """Raised when all configured semantic-judge providers are unavailable."""

