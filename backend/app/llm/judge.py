"""Citation-verified Tier 2 diff judge."""

from typing import Any


async def judge_diff(diff_text: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return findings only after validating ADR quote and diff line references."""
    raise NotImplementedError("Tier 2 diff judging is not implemented yet")

