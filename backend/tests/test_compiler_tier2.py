from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

from app.llm.compiler_tier2 import compile_tier2

pytestmark = pytest.mark.asyncio

ADR = (Path(__file__).parents[2] / "demo-repo/adrs/ADR-002-payment-idempotency.md").read_text()
VERBATIM = "Every payment handler must call verifyIdempotencyKey before creating, capturing or refunding a payment."


def fake_client(rules):
    async def generate_json(*, prompt, schema):
        reply = {"rules": rules}
        jsonschema.validate(reply, schema)
        return reply

    return SimpleNamespace(generate_json=generate_json)


def rule(quote):
    return {"rule": "Check the idempotency key first", "severity": "BLOCK", "quote": quote, "module_patterns": ["services/payments/**"]}


@pytest.mark.parametrize(
    ("quote", "kept"),
    [
        (VERBATIM, True),
        ("Every payment handler\n  must call verifyIdempotencyKey before creating,   capturing or refunding a payment. ", True),
        ("Payment handlers must verify the idempotency key before creating, capturing or refunding a payment.", False),
        (VERBATIM.lower(), False),
        (VERBATIM.replace("verifyIdempotencyKey", "`verifyIdempotencyKey`"), False),
        (" \n ", False),
    ],
    ids=["verbatim", "whitespace", "paraphrased", "case-changed", "markup-added", "blank"],
)
async def test_quote_must_appear_in_adr(quote, kept):
    assert await compile_tier2(ADR, fake_client([rule(quote)])) == (([rule(quote)], 0) if kept else ([], 1))


async def test_whitespace_is_collapsed_in_adr_text_too():
    adr = ADR.replace("must call verifyIdempotencyKey", "must  call\n   verifyIdempotencyKey")
    rules = [rule(VERBATIM), rule("Retries are always safe.")]
    assert await compile_tier2(adr, fake_client(rules)) == ([rule(VERBATIM)], 1)
