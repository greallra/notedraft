import assert from "node:assert/strict";
import { test } from "node:test";
import {
  signatureHeader,
  signToken,
  TOLERANCE_SECONDS,
  verifySignature,
  verifyToken,
} from "./signing.ts";

const SECRET = "test-secret";
const BODY = JSON.stringify({ id: "evt_1", credits: 20 });

test("a correct signature verifies", () => {
  assert.equal(
    verifySignature(BODY, signatureHeader(BODY, SECRET), SECRET),
    true,
  );
});

test("a changed body is refused", () => {
  const header = signatureHeader(BODY, SECRET);
  assert.equal(
    verifySignature(BODY.replace("20", "2000"), header, SECRET),
    false,
  );
});

test("the wrong secret is refused", () => {
  assert.equal(
    verifySignature(BODY, signatureHeader(BODY, "other"), SECRET),
    false,
  );
});

test("an expired signature is refused", () => {
  const t = Math.floor(Date.now() / 1000) - TOLERANCE_SECONDS - 1;
  assert.equal(
    verifySignature(BODY, signatureHeader(BODY, SECRET, t), SECRET),
    false,
  );
});

test("a missing or malformed header is refused", () => {
  assert.equal(verifySignature(BODY, null, SECRET), false);
  assert.equal(verifySignature(BODY, "nonsense", SECRET), false);
});

test("a tampered token is refused", () => {
  const token = signToken({ credits: 20 }, SECRET);
  assert.deepEqual(verifyToken(token, SECRET), { credits: 20 });
  const [, sig] = token.split(".");
  const forged = `${Buffer.from(JSON.stringify({ credits: 2000 })).toString("base64url")}.${sig}`;
  assert.equal(verifyToken(forged, SECRET), null);
});