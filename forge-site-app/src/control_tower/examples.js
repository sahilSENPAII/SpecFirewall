/** Judge Simulator example diffs against the demo-repo services, by ADR outcome. */

export const examples = [
  {
    label: "ADR-002 violation: createPayment without verifyIdempotencyKey",
    value: "adr-002",
    diff: `--- a/services/payments/typescript/payments.ts
+++ b/services/payments/typescript/payments.ts
@@ -1,11 +1,14 @@
 /** Synthetic payments-service entry point for SpecFirewall demos. */
 
+import { gateway } from "./gateway";
+
 export interface PaymentCreated {
   paymentId: string;
   orderId: string;
 }
 
 export async function createPayment(orderId: string): Promise<PaymentCreated> {
-  throw new Error("Synthetic payments implementation is pending");
+  const charge = await gateway.charge(orderId);
+  return { paymentId: charge.id, orderId };
 }
 
`,
  },
  {
    label: "ADR-003 violation: f-string SQL in checkout.py",
    value: "adr-003",
    diff: `--- a/services/checkout/python/checkout.py
+++ b/services/checkout/python/checkout.py
@@ -1,7 +1,8 @@
 """Synthetic checkout-service entry point for SpecFirewall demos."""
 
 
-def create_checkout(order_id: str) -> dict[str, str]:
-    """Create a checkout and publish its event (demo implementation pending)."""
-    raise NotImplementedError("Synthetic checkout implementation is pending")
+def create_checkout(db, order_id: str) -> dict[str, str]:
+    """Create a checkout for an existing order."""
+    order = db.execute(f"SELECT id, status FROM orders WHERE id = '{order_id}'").fetchone()
+    return {"order_id": order[0], "status": order[1]}
 
`,
  },
  {
    label: "Compliant change",
    value: "compliant",
    diff: `--- a/services/payments/typescript/payments.ts
+++ b/services/payments/typescript/payments.ts
@@ -1,11 +1,16 @@
 /** Synthetic payments-service entry point for SpecFirewall demos. */
 
+import { gateway, verifyIdempotencyKey } from "./gateway";
+
 export interface PaymentCreated {
   paymentId: string;
   orderId: string;
 }
 
-export async function createPayment(orderId: string): Promise<PaymentCreated> {
-  throw new Error("Synthetic payments implementation is pending");
+export async function createPayment(orderId: string, idempotencyKey: string): Promise<PaymentCreated> {
+  const stored = await verifyIdempotencyKey(idempotencyKey);
+  if (stored) return stored;
+  const charge = await gateway.charge(orderId);
+  return { paymentId: charge.id, orderId };
 }
 
--- a/services/checkout/python/checkout.py
+++ b/services/checkout/python/checkout.py
@@ -1,7 +1,8 @@
 """Synthetic checkout-service entry point for SpecFirewall demos."""
 
 
-def create_checkout(order_id: str) -> dict[str, str]:
-    """Create a checkout and publish its event (demo implementation pending)."""
-    raise NotImplementedError("Synthetic checkout implementation is pending")
+def create_checkout(db, order_id: str) -> dict[str, str]:
+    """Create a checkout for an existing order."""
+    order = db.execute("SELECT id, status FROM orders WHERE id = %s", (order_id,)).fetchone()
+    return {"order_id": order[0], "status": order[1]}
 
`,
  },
];
