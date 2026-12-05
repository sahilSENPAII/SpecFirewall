/** Synthetic payments-service entry point for SpecFirewall demos. */

export interface PaymentCreated {
  paymentId: string;
  orderId: string;
}

export async function createPayment(orderId: string): Promise<PaymentCreated> {
  throw new Error("Synthetic payments implementation is pending");
}

