"""Unified-diff parsing, imports, manifests, and forbidden-path checks."""

from typing import Any


def check(diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return placeholder findings for orchestrator development. Runs no checks."""
    return []


def inspect_imports(unified_diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply deterministic import and path rules to changed files."""
    raise NotImplementedError("Diff and import inspection is not implemented yet")

