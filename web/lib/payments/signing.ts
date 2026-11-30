// Plain Node (no "server-only", no Next imports): the mock-webhook script and the tests use it too.
import { createHmac, timingSafeEqual } from "node:crypto";

/** Signatures older than this are refused, so a captured request can't be replayed later. */
export const TOLERANCE_SECONDS = 5 * 60;

const nowSeconds = () => Math.floor(Date.now() / 1000);
const hmac = (secret: string, data: string) =>
  createHmac("sha256", secret).update(data).digest("hex");

/** Compares in constant time, so response timing can't reveal how much of a guess was right. */
function safeEqual(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

/** "t=<unix seconds>,v1=<hmac of `t.body`>": the same scheme as Stripe-Signature. */
export function signatureHeader(
  body: string,
  secret: string,
  t = nowSeconds(),
): string {
  return `t=${t},v1=${hmac(secret, `${t}.${body}`)}`;
}

export function verifySignature(
  body: string,
  header: string | null,
  secret: string,
  now = nowSeconds(),
): boolean {
  if (!header) return false;
  const parts = Object.fromEntries(
    header.split(",").map((p) => p.split("=", 2)),
  );
  const t = Number(parts.t);
  if (!Number.isInteger(t) || !parts.v1) return false;
  if (Math.abs(now - t) > TOLERANCE_SECONDS) return false;
  // The timestamp is part of what's signed, so changing it to look fresh breaks the signature.
  return safeEqual(parts.v1, hmac(secret, `${t}.${body}`));
}

/** A tamper-proof token: base64url(JSON) + "." + its HMAC. Used for the checkout session in the URL. */
export function signToken(payload: object, secret: string): string {
  const data = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `${data}.${hmac(secret, data)}`;
}

export function verifyToken<T>(token: string, secret: string): T | null {
  const [data, sig] = token.split(".");
  if (!data || !sig || !safeEqual(sig, hmac(secret, data))) return null;
  return JSON.parse(Buffer.from(data, "base64url").toString()) as T;
}