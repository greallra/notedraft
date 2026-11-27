"use server";

import { and, eq, gt, sql } from "drizzle-orm";
import { z } from "zod";
import { callDraftApi, DraftApiError, type DraftNote } from "@/lib/api";
import { db } from "@/lib/db";
import { notes, users } from "@/lib/db/schema";
import { getOrCreateUser } from "@/lib/user";

export type DraftState = { note?: DraftNote; credits?: number; error?: string };

const Input = z.object({
  text: z.string().trim().min(1, "Add your session notes.").max(2000),
  client_name: z.string().trim().max(50),
  minutes: z.coerce.number().int().min(1).max(480).nullable(),
});

export async function draftNote(_prev: DraftState, form: FormData): Promise<DraftState> {
  const user = await getOrCreateUser();
  if (user.credits < 1) return { error: "You're out of credits." };

  const parsed = Input.safeParse({
    text: form.get("text"),
    client_name: form.get("client_name") ?? "",
    minutes: form.get("minutes") || null,
  });
  if (!parsed.success) return { error: parsed.error.issues[0].message };

  let result;
  try {
    console.log(1, parsed.data);
    
    result = await callDraftApi(parsed.data);
  } catch (e) {
    // No credit taken when drafting fails.
    const msg = e instanceof DraftApiError && e.status === 422 ? e.message : "Drafting failed. Try again.";
    return { error: msg };
  }

  // Take the credit and save the MASKED note together (neon-http runs a batch as one transaction).
  const [updated] = await db.batch([
    db.update(users)
      .set({ credits: sql`${users.credits} - 1` })
      .where(and(eq(users.id, user.id), gt(users.credits, 0)))
      .returning({ credits: users.credits }),
    db.insert(notes).values({
      userId: user.id,
      maskedInput: result.masked_input,
      noteJson: result.masked_note,
      billingCode: result.billing.code,
    }),
  ]);

  // The unmasked note goes back to the browser only. It is never stored or logged.
  const { soap, data, billing, warnings } = result;
  return { note: { soap, data, billing, warnings }, credits: updated[0]?.credits };
}