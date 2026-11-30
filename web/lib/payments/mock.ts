import "server-only";
import { randomUUID } from "node:crypto";
import { z } from "zod";
import { PACKS } from "./packs";
import { signToken, verifySignature, verifyToken } from "./signing";
import { WebhookError, type Pack, type PaymentProvider } from "./types";

function secret(): string {
  const s = process.env.PAYMENTS_WEBHOOK_SECRET;
  if (!s) throw new Error("PAYMENTS_WEBHOOK_SECRET is not set");
  return s;
}

/** What the checkout URL carries. Signed, so the user can't edit `credits` in the address bar. */
export type CheckoutSession = {
  userId: string;
  pack: Pack;
  credits: number;
  exp: number; // ms since epoch
};

// The webhook body's expected shape. Anything else is refused, even with a valid signature.
const Event = z.object({
  id: z.string().min(1),
  type: z.literal("checkout.completed"),
  userId: z.uuid(),
  credits: z.number().int().positive(),
});

export const mockProvider: PaymentProvider = {
  async createCheckout({ userId, pack }) {
    const session: CheckoutSession = {
      userId,
      pack,
      credits: PACKS[pack].credits,
      exp: Date.now() + 30 * 60_000, // 30 minutes, like a Stripe Checkout Session
    };
    return { url: `/mock-checkout?session=${signToken(session, secret())}` };
  },

  async parseWebhook(req) {
    // Raw text, not req.json(): the signature covers the exact bytes, and re-serialising could change them.
    const body = await req.text();
    if (!verifySignature(body, req.headers.get("x-mock-signature"), secret())) {
      throw new WebhookError("Invalid or expired signature.");
    }
    let json: unknown;
    try {
      json = JSON.parse(body);
    } catch {
      throw new WebhookError("Body is not JSON.");
    }
    const parsed = Event.safeParse(json);
    if (!parsed.success) throw new WebhookError("Unexpected event shape.");
    return { ...parsed.data, provider: "mock" };
  },
};

/** For the mock checkout page: the session if it's genuine and not expired, else null. */
export function readCheckoutSession(token: string): CheckoutSession | null {
  const session = verifyToken<CheckoutSession>(token, secret());
  return session && session.exp > Date.now() ? session : null;
}

/** What "Stripe" would send after a successful payment: a new event id every time. */
export function completedEvent(session: CheckoutSession) {
  return {
    id: `evt_mock_${randomUUID()}`,
    type: "checkout.completed",
    userId: session.userId,
    credits: session.credits,
  };
}

export { secret as mockWebhookSecret };
