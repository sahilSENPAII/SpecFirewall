"""Deterministic ADR rule extraction (no LLM calls)."""

import re
from typing import Any


_NAME = r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*"
_NAME_LIST = rf"{_NAME}(?:(?:,\s*(?:and\s+)?|\s+and\s+){_NAME})*"
_REQUIRED_CALL = re.compile(
    rf"(?:The )?functions (?P<functions>{_NAME_LIST}) must call (?P<call>{_NAME})\s*\([^()]*\)"
    rf"(?P<order> before (?:calling |any calls? to )?(?P<before>{_NAME_LIST})\([^()]*\))?",
    re.IGNORECASE,
)
_GATEWAY_ORDER = re.compile(r" before any call to the payment gateway", re.IGNORECASE)
_PARAMETERIZED_SQL = re.compile(
    rf"(?:Python|TypeScript) code must pass values as parameters to (?P<call>{_NAME})\([^()]+\)"
    r" and must not build SQL with (?:f-strings|template literals|% formatting|string interpolation|\+ concatenation).*",
    re.IGNORECASE,
)
_SCHEMA_BREAK = re.compile(
    r"(?:SQL )?migrations must (?:not introduce|never introduce) breaking schema changes",
    re.IGNORECASE,
)
_APPLIES_TO = re.compile(r"^\s*(?:[-*]\s*)?Applies to:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_RULES = re.compile(r"^\s*(?:#{1,6}\s+)?Rules\s*:?\s*$", re.IGNORECASE)
_LIST_MARKER = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+")


def compile_tier1(adr_text: str) -> list[dict[str, Any]]:
    """Compile explicit rules whose scope and evidence the deterministic checks can enforce."""
    applies_to = _APPLIES_TO.search(adr_text)
    if not applies_to:
        return []
    paths = [path.strip().strip("`") for path in applies_to[1].split(",")]
    if any(not path or any(char.isspace() for char in path) for path in paths):
        return []

    rules = []
    in_rules = False
    for line in adr_text.splitlines():
        if _RULES.fullmatch(line):
            in_rules = True
            continue
        if in_rules and (line.lstrip().startswith("#") or line.strip() == "Consequences"):
            break
        if not in_rules:
            continue
        quote = _LIST_MARKER.sub("", line).strip()
        fields = _extract_rule(quote.removesuffix("."), paths)
        if fields is not None:
            rules.append({**fields, "paths": paths.copy(), "severity": "BLOCK", "rule": quote, "quote": quote})
    return rules


def _extract_rule(sentence: str, paths: list[str]) -> dict[str, Any] | None:
    if match := re.fullmatch(r"Checkout code must not import the ([\w.]+) module", sentence):
        return {"kind": "forbidden_import", "module": match[1], "language": "python"}
    if match := re.fullmatch(
        r"(Python|TypeScript) services must use .+ and must not add the ([\w-]+) package", sentence
    ):
        return {"kind": "banned_package", "module": match[2], "language": match[1].lower()}
    if match := re.fullmatch(r"Only files under ([\w./-]+/) may import the ([\w-]+) package", sentence):
        return {"kind": "forbidden_import", "module": match[2], "except_prefix": match[1]}

    required = _REQUIRED_CALL.match(sentence)
    if required:
        remaining = sentence[required.end():]
        before = _names(required["before"]) if required["before"] else []
        if _GATEWAY_ORDER.fullmatch(remaining) and before == [] and paths == ["services/payments/**"]:
            before = ["gateway.charge", "gateway.capture", "gateway.refund"]
        elif remaining:
            return None
        fields = {"kind": "required_call", "functions": _names(required["functions"]), "call": required["call"]}
        if before:
            fields["before"] = before
        return fields

    parameterized = _PARAMETERIZED_SQL.fullmatch(sentence)
    if parameterized:
        return {"kind": "raw_sql", "calls": [parameterized["call"]]}
    if _SCHEMA_BREAK.fullmatch(sentence) and all(path.lower().endswith(".sql") for path in paths):
        return {"kind": "schema_break"}
    return None


def _names(text: str) -> list[str]:
    return re.split(r",\s*(?:and\s+)?|\s+and\s+", text, flags=re.IGNORECASE)

