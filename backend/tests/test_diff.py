import pytest

from app.ast_engine.diff import FileDiff, Hunk, parse

DIFF = "\n".join(
    [
        "diff --git a/services/payments/typescript/gateway.ts b/services/payments/typescript/gateway.ts",
        "new file mode 100644",
        "index 0000000..1111111",
        "--- /dev/null",
        "+++ b/services/payments/typescript/gateway.ts",
        "@@ -0,0 +1,2 @@",
        "+export const gateway = {};",
        "+export default gateway;",
        "diff --git a/services/payments/typescript/payments.ts b/services/payments/typescript/payments.ts",
        "index 2222222..3333333 100644",
        "--- a/services/payments/typescript/payments.ts",
        "+++ b/services/payments/typescript/payments.ts",
        "@@ -1,2 +1,3 @@",
        " /** Synthetic payments-service entry point for SpecFirewall demos. */",
        "+import { gateway } from './gateway';",
        " ",
        "@@ -6,5 +7,6 @@ export interface PaymentCreated {",
        " }",
        "",
        " export async function createPayment(orderId: string): Promise<PaymentCreated> {",
        '-  throw new Error("Synthetic payments implementation is pending");',
        "+  await verifyIdempotencyKey(orderId);",
        "+  return gateway.charge(orderId);",
        " }",
        "\\ No newline at end of file",
        "diff --git a/services/payments/migrations/001_legacy.sql b/services/payments/migrations/001_legacy.sql",
        "deleted file mode 100644",
        "index 4444444..0000000",
        "--- a/services/payments/migrations/001_legacy.sql",
        "+++ /dev/null",
        "@@ -1,2 +0,0 @@",
        "--- legacy table",
        "-CREATE TABLE legacy (id int);",
        "--- a/services/checkout/python/checkout.py\t2026-12-11 01:00:00",
        "+++ b/services/checkout/python/checkout.py\t2026-12-11 02:00:00",
        "@@ -6 +6 @@ def create_checkout(order_id: str) -> dict[str, str]:",
        '-    raise NotImplementedError("Synthetic checkout implementation is pending")',
        '+    return {"order_id": order_id}',
    ]
)


def test_parse_added_modified_and_deleted_files_with_new_line_numbers():
    assert parse(DIFF) == [
        FileDiff(
            "services/payments/typescript/gateway.ts",
            "added",
            [Hunk(1, ["export const gateway = {};", "export default gateway;"], [(1, "export const gateway = {};"), (2, "export default gateway;")])],
        ),
        FileDiff(
            "services/payments/typescript/payments.ts",
            "modified",
            [
                Hunk(
                    1,
                    ["/** Synthetic payments-service entry point for SpecFirewall demos. */", "import { gateway } from './gateway';", ""],
                    [(2, "import { gateway } from './gateway';")],
                ),
                Hunk(
                    7,
                    [
                        "}",
                        "",
                        "export async function createPayment(orderId: string): Promise<PaymentCreated> {",
                        "  await verifyIdempotencyKey(orderId);",
                        "  return gateway.charge(orderId);",
                        "}",
                    ],
                    [(10, "  await verifyIdempotencyKey(orderId);"), (11, "  return gateway.charge(orderId);")],
                ),
            ],
        ),
        FileDiff("services/payments/migrations/001_legacy.sql", "deleted", [Hunk(0)]),
        FileDiff(
            "services/checkout/python/checkout.py",
            "modified",
            [Hunk(6, ['    return {"order_id": order_id}'], [(6, '    return {"order_id": order_id}')])],
        ),
    ]


def test_parse_ignores_text_outside_hunks():
    assert parse("") == []
    assert parse("Binary files a/logo.png and b/logo.png differ\n") == []


@pytest.mark.parametrize(
    "diff",
    [
        "gateway.charge(request)",
        "*** Begin Patch\n+gateway.charge(request)",
        "--- /dev/null\n+++ b/a.ts\n@@\n+gateway.charge(request)",
        "--- /dev/null\n+++ b/a.ts\n@@ -0,0 +1 @@\n+// note\n+gateway.charge(request)",
        "--- /dev/null\n+++ b/a.ts\n@@ -0,0 +1,9 @@\n+// note\ndiff --git a/b.ts b/b.ts\n--- /dev/null\n+++ b/b.ts",
    ],
)
def test_added_code_outside_a_valid_hunk_is_rejected(diff):
    with pytest.raises(ValueError):
        parse(diff)


def test_form_feed_and_line_separator_do_not_split_a_line():
    diff = "--- /dev/null\r\n+++ b/a.py\r\n@@ -0,0 +1,2 @@\r\n+# a\fb\u2028c\r\n+import os\r\n"
    assert parse(diff)[0].hunks[0].added == [(1, "# a\fb\u2028c"), (2, "import os")]


def test_diffs_without_added_code_are_accepted():
    assert parse("") == []
    assert parse("diff --git a/a.ts b/b.ts\nsimilarity index 100%\nrename from a.ts\nrename to b.ts\n") == []
    assert parse("diff --git a/a.png b/a.png\nBinary files a/a.png and b/a.png differ\n") == []
