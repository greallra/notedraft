import "server-only";
import { mockProvider } from "./mock";
import type { PaymentProvider } from "./types";

/** The one place that knows which provider is in use. Everything else asks for "the" provider. */
export function getPaymentProvider(): PaymentProvider {
  const name = process.env.PAYMENTS ?? "mock";
  if (name === "mock") return mockProvider;
  // Stripe later: if (name === "stripe") return stripeProvider;
  throw new Error(`Unknown PAYMENTS provider: ${name}`);
}

export { WebhookError, type Pack, type PaymentEvent } from "./types";
export { PACKS } from "./packs";
