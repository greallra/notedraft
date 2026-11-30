import { applyPaymentEvent } from "@/lib/payments/apply";
import { getPaymentProvider, WebhookError } from "@/lib/payments";

// Called server to server by the payment provider (or by our mock checkout, the same way). Public on purpose:
// the signature, not a login, proves who sent it.
export async function POST(req: Request) {
  let event;
  try {
    event = await getPaymentProvider().parseWebhook(req);
  } catch (e) {
    // 400 = "never send this again". Anything else is our bug: let it 500, so the provider retries later.
    if (e instanceof WebhookError) {
      return Response.json({ error: e.message }, { status: 400 });
    }
    throw e;
  }

  const balance = await applyPaymentEvent(event);
  // Ids and amounts only, never personal details (CLAUDE.md).
  console.log(
    `payment event id=${event.id} provider=${event.provider} credits=${event.credits} applied=${balance !== null}`,
  );
  // 200 for duplicates too: "already handled" is success, and a non-200 would make the provider keep retrying.
  // Never a redirect: Stripe doesn't follow them.
  return Response.json({ received: true, duplicate: balance === null });
}
