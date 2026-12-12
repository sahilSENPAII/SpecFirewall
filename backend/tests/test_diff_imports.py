from pathlib import Path

import pytest

from app.ast_engine.diff_imports import check
from app.llm.compiler_tier1 import compile_tier1


def rules_for(adr):
    folder = Path(__file__).parents[2] / "demo-repo" / "adrs"
    text = next(folder.glob(f"{adr}-*.md")).read_text(encoding="utf-8")
    return [{**rule, "rule_id": f"{adr}-{i}", "adr_page_id": adr} for i, rule in enumerate(compile_tier1(text))]


RULES = rules_for("ADR-001") + rules_for("ADR-004")


def patch(path, text):
    lines = text.splitlines()
    return f"--- a/{path}\n+++ b/{path}\n@@ -8,0 +9,{len(lines)} @@\n" + "\n".join("+" + line for line in lines)


@pytest.mark.parametrize("path,code,module,line", [
    ("checkout/a.py", "import os, payments.ledger as db", "payments.ledger", 9),
    ("checkout/a.py", "from payments import (\n    ledger as db,\n)", "payments.ledger", 10),
    ("checkout/a.py", "from payments.ledger.entries import write", "payments.ledger", 9),
    ("checkout/a.py", "from payments.ledger import *", "payments.ledger", 9),
    ("checkout/a.py", "import requests as client", "requests", 9),
    ("billing/requirements-dev.txt", "Requests[security]>=2", "requests", 9),
    ("billing/package.json", '{"dependencies": {"axios": "^1"}}', "axios", 9),
    ("billing/a.ts", "import client from 'axios';", "axios", 9),
    ("billing/a.tsx", "export { x } from 'axios/lib';", "axios", 9),
    ("checkout/a.ts", "const s = require('stripe');", "stripe", 9),
    ("payments/typescript/gateway2/a.ts", "await import('stripe');", "stripe", 9),
])
def test_demo_rule(path, code, module, line):
    path = "services/" + path
    finding, = check(patch(path, code), RULES)
    rule, = [rule for rule in RULES if rule["module"] == module]
    assert finding["quote"] == rule["quote"]
    assert finding["rule_id"] == rule["rule_id"]
    assert (finding["file"], finding["line"], finding["severity"]) == (path, line, "BLOCK")


@pytest.mark.parametrize("path,code", [
    ("services/payments/typescript/gateway/a.ts", "import s from 'stripe'"),
    ("services/checkout/a.py", "import payments.ledger2, requests_mock"),
    ("services/payments/a.py", "import payments.ledger"),
    ("services/a.ts", "// require('stripe')\nconst note = \"import 'axios'\""),
    ("services/a.py", "# import requests\nimport axios"),
    ("services/a.ts", "import 'requests'; import 'axios-extra'"),
    ("services/package.json", '{"axios-extra": "1"}'),
    ("services/package.json", '{"scripts": {"axios": "node test.js"}}'),
    ("scripts/a.py", "import requests"),
])
def test_out_of_scope(path, code):
    assert check(patch(path, code), RULES) == []


def test_context_and_removals():
    diff = "--- a/services/a.py\n+++ b/services/a.py\n@@ -1,2 +1,2 @@\n import requests\n-import stripe\n+pass"
    assert check(diff, RULES) == []


def test_dependency_section_in_context():
    diff = '--- a/services/package.json\n+++ b/services/package.json\n@@ -1,2 +1,3 @@\n "devDependencies": {\n+ "axios": "1"\n }'
    finding, = check(diff, RULES)
    assert finding["line"] == 2
