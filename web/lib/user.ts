import "server-only";
import { auth } from "@clerk/nextjs/server";
import { eq } from "drizzle-orm";
import { db } from "./db";
import { users } from "./db/schema";

export async function getOrCreateUser() {
  const { userId } = await auth.protect();               // throws / redirects if signed out
  await db.insert(users).values({ clerkId: userId }).onConflictDoNothing();
  const [user] = await db.select().from(users).where(eq(users.clerkId, userId));
  return user;
}