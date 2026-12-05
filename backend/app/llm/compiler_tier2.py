"""Semantic ADR rule extraction with verbatim-quote validation."""

from typing import Any


async def compile_tier2(adr_text: str) -> list[dict[str, Any]]:
    """Compile semantic rules and reject any quote absent from the ADR text."""
    raise NotImplementedError("Tier 2 ADR compilation is not implemented yet")

