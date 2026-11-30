import { integer, jsonb, pgTable, text, timestamp, uuid } from "drizzle-orm/pg-core";

export const users = pgTable("users", {
  id: uuid("id").primaryKey().defaultRandom(),
  clerkId: text("clerk_id").notNull().unique(),
  credits: integer("credits").notNull().default(5),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

export const notes = pgTable("notes", {
  id: uuid("id").primaryKey().defaultRandom(),
  userId: uuid("user_id").notNull().references(() => users.id),
  maskedInput: text("masked_input").notNull(),
  noteJson: jsonb("note_json").notNull(),          // the MASKED note
  billingCode: text("billing_code").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});


export const paymentEvents = pgTable("payment_events", {
  id: text("id").primaryKey(), // the provider's event id: the primary key makes processing exactly-once
  provider: text("provider").notNull(), // "mock" | "stripe"
  userId: uuid("user_id")
    .notNull()
    .references(() => users.id),
  credits: integer("credits").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true })
    .notNull()
    .defaultNow(),
});