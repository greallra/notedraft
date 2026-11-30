"use server";

import { redirect } from "next/navigation";
import { getPaymentProvider } from "@/lib/payments";
import { getOrCreateUser } from "@/lib/user";

export async function buyCredits() {
  const user = await getOrCreateUser();
  const { url } = await getPaymentProvider().createCheckout({ userId: user.id, pack: "notes_20" });
  redirect(url); // to the provider's checkout page (mock now, Stripe later)
}
