// Like `stripe trigger`: send webhooks to the running dev server by hand.
//   pnpm mock-webhook --user <users.id>                              a new, correctly signed event (+20)
//   pnpm mock-webhook --user <users.id> --replay evt_mock_…          the same event id again: must change nothing
//   pnpm mock-webhook --user <users.id> --bad-signature              signed with the wrong secret: must get a 400
//   pnpm mock-webhook --user <users.id> --expired                    signed 10 minutes ago: must get a 400
import { randomUUID } from "node:crypto";
import { parseArgs } from "node:util";
import { signatureHeader } from "../lib/payments/signing.ts";

const { values } = parseArgs({
  options: {
    user: { type: "string" },
    credits: { type: "string", default: "20" },
    replay: { type: "string" },
    "bad-signature": { type: "boolean", default: false },
    expired: { type: "boolean", default: false },
    url: { type: "string", default: "http://localhost:3000/api/payments/webhook" },
  },
});

const secret = process.env.PAYMENTS_WEBHOOK_SECRET;
if (!values.user || !secret) {
  console.error("Need --user <users.id> (shown on /billing) and PAYMENTS_WEBHOOK_SECRET in .env.local");
  process.exit(1);
}

const event = {
  id: values.replay ?? `evt_mock_${randomUUID()}`,
  type: "checkout.completed",
  userId: values.user,
  credits: Number(values.credits),
};
const body = JSON.stringify(event);
const t = Math.floor(Date.now() / 1000) - (values.expired ? 10 * 60 : 0);
const signature = signatureHeader(body, values["bad-signature"] ? "wrong-secret" : secret, t);

const res = await fetch(values.url, {
  method: "POST",
  headers: { "content-type": "application/json", "x-mock-signature": signature },
  body,
});
console.log(`event ${event.id} → ${res.status} ${await res.text()}`);
