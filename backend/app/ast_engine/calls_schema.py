"""Required-call, database-access, and schema compatibility checks."""

from typing import Any


def check(diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return placeholder findings for orchestrator development. Runs no checks."""
    return []


def inspect_calls_and_schema(unified_diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Inspect required wrappers, direct database calls, and schema changes."""
    raise NotImplementedError("Call and schema inspection is not implemented yet")

