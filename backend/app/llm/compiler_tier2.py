"""Semantic ADR rule extraction with verbatim-quote validation."""

from typing import Any

from app.llm.client import StructuredLLMClient

SCHEMA = {
    "type": "object",
    "properties": {
        "rules": {
            "type": "array",
            "maxItems": 20,
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string", "minLength": 1, "maxLength": 300},
                    "severity": {"enum": ["BLOCK", "WARN"]},
                    "quote": {"type": "string", "minLength": 1, "maxLength": 1000},
                    "module_patterns": {"type": "array", "maxItems": 10, "items": {"type": "string", "minLength": 1}},
                },
                "required": ["rule", "severity", "quote", "module_patterns"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["rules"],
    "additionalProperties": False,
}

PROMPT = """You compile an Architecture Decision Record (ADR) into rules that a reviewer can check against a code diff.
Return one entry for each rule the ADR states about code:
- rule: one short imperative sentence.
- severity: BLOCK only when the ADR says must, must not, never or only for this rule; otherwise WARN.
- quote: the exact sentence from the ADR that states the rule, copied verbatim, character for character, including punctuation and backticks. Do not shorten, merge, fix or reword it.
- module_patterns: the path globs the ADR names for this rule, as written; an empty list if it names none.
Quotes are checked against the ADR text and any quote that is not an exact copy is discarded. If you cannot copy the sentence exactly, return no rule rather than paraphrase. Return {"rules": []} if the ADR states no rule.

ADR:
"""


async def compile_tier2(adr_text: str, client: StructuredLLMClient) -> tuple[list[dict[str, Any]], int]:
    """Compile semantic rules and reject any quote absent from the ADR text; returns (rules, rejected count)."""
    reply = await client.generate_json(prompt=PROMPT + adr_text, schema=SCHEMA)
    text = " ".join(adr_text.split())
    kept = [rule for rule in reply["rules"] if (quote := " ".join(rule["quote"].split())) and quote in text]
    return kept, len(reply["rules"]) - len(kept)
