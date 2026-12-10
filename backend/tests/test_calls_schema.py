from pathlib import Path
import difflib

import pytest

from app.ast_engine import calls_schema
from app.ast_engine.diff import parse

DEMO = Path(__file__).parents[2] / "demo-repo"
PAYMENTS = "services/payments/typescript/payments.ts"
CHECKOUT = "services/checkout/python/checkout.py"
PAYMENTS_TS = (DEMO / PAYMENTS).read_text()
CHECKOUT_PY = (DEMO / CHECKOUT).read_text()
STUB_TS = '  throw new Error("Synthetic payments implementation is pending");\n'
STUB_PY = '    raise NotImplementedError("Synthetic checkout implementation is pending")\n'

GOVERNING = {"adr_version": 1, "tier": 1, "severity": "BLOCK"}
IDEMPOTENCY = {
    **GOVERNING,
    "rule_id": "adr-2-T1-R1",
    "adr_page_id": "adr-2",
    "rule": "Call verifyIdempotencyKey before the payment gateway",
    "quote": "The functions createPayment, capturePayment and refundPayment must call verifyIdempotencyKey(request.idempotencyKey) before any call to the payment gateway.",
    "kind": "required_call",
    "functions": ["createPayment", "capturePayment", "refundPayment"],
    "call": "verifyIdempotencyKey",
    "before": ["gateway.charge", "gateway.capture", "gateway.refund"],
    "paths": ["services/payments/**"],
}
RAW_SQL = {
    **GOVERNING,
    "rule_id": "adr-3-T1-R1",
    "adr_page_id": "adr-3",
    "rule": "Pass SQL values as parameters",
    "quote": "SQL statements must be parameterized and must never be built by string interpolation or concatenation of request data.",
    "kind": "raw_sql",
    "calls": ["db.execute", "db.query"],
    "paths": ["services/**"],
}
SCHEMA_BREAK = {
    **GOVERNING,
    "rule_id": "adr-9-T1-R1",
    "adr_page_id": "adr-9",
    "rule": "Keep migrations backward compatible",
    "quote": "Migrations must never drop, rename or retype a column that deployed code still reads.",
    "kind": "schema_break",
    "paths": ["**/migrations/*.sql"],
}
RULES = [IDEMPOTENCY, RAW_SQL, SCHEMA_BREAK]


def unified_diff(path, old, new):
    old_path = f"a/{path}" if old else "/dev/null"
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), old_path, f"b/{path}"))


def finding(rule, path, line, message):
    return {
        "rule_id": rule["rule_id"],
        "adr_page_id": rule["adr_page_id"],
        "severity": rule["severity"],
        "file": path,
        "line": line,
        "message": message,
        "quote": rule["quote"],
    }


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("  const payment = await gateway.charge(orderId);\n  return { paymentId: payment.id, orderId };\n", "createPayment does not call verifyIdempotencyKey."),
        (
            "  const payment = await gateway.charge(orderId);\n  await verifyIdempotencyKey(orderId);\n  return { paymentId: payment.id, orderId };\n",
            "createPayment calls gateway.charge before verifyIdempotencyKey.",
        ),
        ("  await verifyIdempotencyKey(orderId);\n  const payment = await gateway.charge(orderId);\n  return { paymentId: payment.id, orderId };\n", None),
    ],
    ids=["missing", "after-gateway", "guarded"],
)
def test_create_payment_must_verify_idempotency_key_first(body, message):
    diff = unified_diff(PAYMENTS, PAYMENTS_TS, PAYMENTS_TS.replace(STUB_TS, body))
    expected = [finding(IDEMPOTENCY, PAYMENTS, 8, message)] if message else []
    assert calls_schema.check(diff, RULES) == expected


def test_partial_hunk_inside_create_payment_raises_nothing():
    body = (
        "  const order = await orders.load(orderId);\n"
        "  const amount = order.total;\n"
        "  const currency = order.currency;\n"
        "  const customer = order.customerId;\n"
        "  const description = `Order ${orderId}`;\n"
        "  const metadata = { orderId, customer };\n"
        "  const options = { amount, currency, customer, description, metadata };\n"
        "  const payment = await gateway.charge(options);\n"
        "  return { paymentId: payment.id, orderId };\n"
    )
    old = PAYMENTS_TS.replace(STUB_TS, body)
    diff = unified_diff(PAYMENTS, old, old.replace("`Order ${orderId}`", "`Payment for order ${orderId}`"))
    [hunk] = parse(diff)[0].hunks
    assert "  const payment = await gateway.charge(options);" in hunk.new_lines
    assert not any(line.startswith("export async function") or line == "}" for line in hunk.new_lines)
    assert calls_schema.check(diff, RULES) == []


def test_class_method_fragment_is_checked():
    old = (
        "export class Payments {\n"
        '  private readonly name = "payments";\n'
        "  private readonly retries = 3;\n"
        "  private readonly timeoutMs = 2000;\n"
        "\n"
        "  async capturePayment(id: string) {\n"
        "    return id;\n"
        "  }\n"
        "\n"
        '  status() { return "ok"; }\n'
        '  private readonly region = "eu";\n'
        "}\n"
    )
    diff = unified_diff(PAYMENTS, old, old.replace("    return id;", "    return this.gateway.capture(id);"))
    assert parse(diff)[0].hunks[0].new_lines[0] == "  private readonly timeoutMs = 2000;"
    assert calls_schema.check(diff, RULES) == [finding(IDEMPOTENCY, PAYMENTS, 6, "capturePayment does not call verifyIdempotencyKey.")]


def test_file_outside_rule_paths_is_ignored():
    new = PAYMENTS_TS.replace(STUB_TS, "  return gateway.charge(orderId);\n")
    assert calls_schema.check(unified_diff("tools/payments.ts", PAYMENTS_TS, new), RULES) == []


@pytest.mark.parametrize(
    ("old", "new", "flagged"),
    [
        ("", CHECKOUT_PY.replace(STUB_PY, "    return {}\n"), True),
        (CHECKOUT_PY, CHECKOUT_PY.replace(STUB_PY, "    return {}\n"), False),
        (CHECKOUT_PY, CHECKOUT_PY.replace(STUB_PY, "    return {}\n\n\ndef cancel_checkout(order_id: str) -> None:\n    pass\n"), True),
    ],
    ids=["new-file", "end-not-visible", "next-def-visible"],
)
def test_python_function_is_judged_only_when_its_end_is_visible(old, new, flagged):
    rule = {**IDEMPOTENCY, "functions": ["create_checkout"], "call": "publish_event", "before": [], "paths": ["services/checkout/**"]}
    expected = [finding(rule, CHECKOUT, 4, "create_checkout does not call publish_event.")] if flagged else []
    assert calls_schema.check(unified_diff(CHECKOUT, old, new), [rule]) == expected


@pytest.mark.parametrize(
    ("statement", "callee"),
    [
        ("""row = db.execute(f"SELECT status FROM orders WHERE id = '{order_id}'").fetchone()""", "db.execute"),
        ("""row = db.execute("SELECT status FROM orders WHERE id = '%s'" % order_id).fetchone()""", "db.execute"),
        ("""row = db.execute("SELECT status FROM orders WHERE id = '{}'".format(order_id)).fetchone()""", "db.execute"),
        ("""row = db.execute("SELECT status FROM orders WHERE id = '" + order_id + "'").fetchone()""", "db.execute"),
        ("""row = self.db.execute(f"SELECT status FROM orders WHERE id = '{order_id}'").fetchone()""", "self.db.execute"),
        ("""row = db.execute("SELECT status FROM orders WHERE id = %s", (order_id,)).fetchone()""", None),
        ("""row = cache.get(f"order:{order_id}")""", None),
    ],
    ids=["f-string", "percent", "format", "concatenation", "attribute-db", "parameterized", "other-call"],
)
def test_python_raw_sql(statement, callee):
    new = CHECKOUT_PY.replace(STUB_PY, f"    {statement}\n    return {{\"status\": row[0]}}\n")
    expected = [finding(RAW_SQL, CHECKOUT, 6, f"{callee} is called with SQL built from strings instead of parameters.")] if callee else []
    assert calls_schema.check(unified_diff(CHECKOUT, CHECKOUT_PY, new), RULES) == expected


@pytest.mark.parametrize(
    ("statement", "flagged"),
    [
        ("const rows = await db.query(`SELECT id FROM payments WHERE order_id = '${orderId}'`);", True),
        ("const rows = await db.query(\"SELECT id FROM payments WHERE order_id = '\" + orderId + \"'\");", True),
        ('const rows = await db.query("SELECT id FROM payments WHERE order_id = $1", [orderId]);', False),
        ("const rows = await db.query(`SELECT id FROM payments WHERE order_id = $1`, [orderId]);", False),
    ],
    ids=["template-literal", "concatenation", "parameterized", "static-template"],
)
def test_typescript_raw_sql(statement, flagged):
    body = f"  await verifyIdempotencyKey(orderId);\n  {statement}\n  return {{ paymentId: rows[0].id, orderId }};\n"
    diff = unified_diff(PAYMENTS, PAYMENTS_TS, PAYMENTS_TS.replace(STUB_TS, body))
    expected = [finding(RAW_SQL, PAYMENTS, 10, "db.query is called with SQL built from strings instead of parameters.")]
    assert calls_schema.check(diff, RULES) == (expected if flagged else [])


@pytest.mark.parametrize(
    ("statement", "breaking"),
    [
        ("ALTER TABLE payments DROP COLUMN legacy_total;", "DROP COLUMN"),
        ("DROP TABLE payment_attempts;", "DROP TABLE"),
        ("ALTER TABLE payments RENAME COLUMN total TO amount;", "RENAME COLUMN"),
        ("ALTER TABLE payments RENAME TO charges;", "RENAME TO"),
        ("ALTER TABLE payments ALTER COLUMN amount TYPE numeric(12, 2);", "ALTER COLUMN amount TYPE"),
        ("ALTER TABLE payments ADD COLUMN note text;", None),
        ("-- DROP TABLE payment_attempts once the backfill is done", None),
    ],
    ids=["drop-column", "drop-table", "rename-column", "rename-table", "alter-type", "add-column", "comment"],
)
def test_migration_schema_breaks(statement, breaking):
    path = "services/payments/migrations/004_payments.sql"
    diff = unified_diff(path, "", f"BEGIN;\n{statement}\nCOMMIT;\n")
    expected = [finding(SCHEMA_BREAK, path, 2, f"The migration adds {breaking}, which breaks the existing schema.")]
    assert calls_schema.check(diff, RULES) == (expected if breaking else [])


def test_root_level_migration_matches_leading_double_star():
    diff = unified_diff("migrations/004_payments.sql", "", "DROP TABLE payment_attempts;\n")
    assert [finding["file"] for finding in calls_schema.check(diff, RULES)] == ["migrations/004_payments.sql"]


def test_unparseable_hunk_is_skipped():
    new = PAYMENTS_TS.replace(STUB_TS, "  const payment = await gateway.charge(orderId;\n")
    assert calls_schema.check(unified_diff(PAYMENTS, PAYMENTS_TS, new), RULES) == []
