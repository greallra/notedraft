import "server-only";
import { sql } from "drizzle-orm";
import { db } from "@/lib/db";
import type { PaymentEvent } from "./types";

/**
 * Records the event and adds its credits in ONE statement, so it's atomic.
 * Returns the new balance, or null if this event id was already processed (a retry or replay: nothing changes).
 *
 * The primary key on payment_events.id does the de-duplication. A "check if seen, then insert" in two queries
 * would race: two retries arriving together would both see "not seen" and both add credits.
 */
export async function applyPaymentEvent(event: PaymentEvent): Promise<number | null> {
  const result = await db.execute(sql`
    with inserted as (
      insert into payment_events (id, provider, user_id, credits)
      values (${event.id}, ${event.provider}, ${event.userId}, ${event.credits})
      on conflict (id) do nothing
      returning user_id, credits
    )
    update users set credits = users.credits + inserted.credits
    from inserted
    where users.id = inserted.user_id
    returning users.credits
  `);
  return result.rows.length ? Number(result.rows[0].credits) : null;
}
