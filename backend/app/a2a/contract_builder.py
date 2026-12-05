"""Merge linked ADRs, owners, and compiled rules into a pre-flight contract."""

from typing import Any


def build_contract(*, issue_key: str, adr_pages: list[dict[str, Any]], owner_map: dict[str, Any]) -> dict[str, Any]:
    """Create the markdown and structured form of a Jira pre-flight contract."""
    raise NotImplementedError("Contract assembly is not implemented yet")

