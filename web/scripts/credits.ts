// Show every user's balance and the latest payment events: the "did it work?" check for webhook tests.
//   pnpm credits
import { neon } from "@neondatabase/serverless";

const sql = neon(process.env.DATABASE_URL!);
console.log("users");
console.table(await sql`select id, credits from users order by created_at`);
console.log("latest payment_events");
console.table(await sql`select id, user_id, credits, created_at from payment_events order by created_at desc limit 5`);
