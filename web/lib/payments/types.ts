export type Pack = "notes_20";

export interface PaymentProvider {
  /** Start a purchase; returns the URL to send the user to. */
  createCheckout(input: {
    userId: string;
    pack: Pack;
  }): Promise<{ url: string }>;
  /** Verify a webhook and turn it into our own event, or throw WebhookError if it isn't genuine. */
  parseWebhook(req: Request): Promise<PaymentEvent>;
}

export type PaymentEvent = {
  id: string;
  type: "checkout.completed";
  userId: string;
  credits: number;
  provider: "mock" | "stripe";
};

/** The request isn't a genuine event (bad signature, too old, wrong shape). The route turns it into a 400. */
export class WebhookError extends Error {}