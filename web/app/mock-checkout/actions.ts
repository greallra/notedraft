"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { completedEvent, mockWebhookSecret, readCheckoutSession } from "@/lib/payments/mock";
import { signatureHeader } from "@/lib/payments/signing";
import { getOrCreateUser } from "@/lib/user";

// "Pay (test)": what Stripe does after a card is charged. It sends the webhook; it never adds credits itself.
export async function payMock(token: string) {
  const user = await getOrCreateUser();
  const session = readCheckoutSession(token);
  // A session for someone else (or a forged/expired one) is treated as a canceled checkout.
  if (!session || session.userId !== user.id) redirect("/billing?canceled=1");

  // A real HTTP POST to our own webhook, not a function call: the same path a Stripe webhook takes.
  const h = await headers();
  const origin = `${h.get("x-forwarded-proto") ?? "http"}://${h.get("host")}`;
  const body = JSON.stringify(completedEvent(session));
  const res = await fetch(`${origin}/api/payments/webhook`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-mock-signature": signatureHeader(body, mockWebhookSecret()) },
    body,
  });
  if (!res.ok) throw new Error(`Payment webhook returned ${res.status}`);

  // Only after the webhook has replied 200, like Stripe's success_url.
  redirect("/billing?success=1");
}
