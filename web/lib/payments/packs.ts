import type { Pack } from "./types.ts";

export const PACKS: Record<
  Pack,
  { credits: number; label: string; price: string }
> = {
  notes_20: { credits: 20, label: "20 notes", price: "$9.00" },
};