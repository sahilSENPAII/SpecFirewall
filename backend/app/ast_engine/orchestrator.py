"""Verification pipeline and verdict-cache coordination."""

from typing import Any


async def verify_diff(*, issue_key: str, unified_diff: str, commit_sha: str | None) -> dict[str, Any]:
    """Run Tier 1, conditionally run Tier 2, apply waivers, and persist the verdict."""
    raise NotImplementedError("Verification orchestration is not implemented yet")

