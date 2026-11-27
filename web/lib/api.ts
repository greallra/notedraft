import "server-only";

export type DraftNote = {
  soap: { subjective: string; objective: string; assessment: string; plan: string };
  data: { goal: string; result: string }[];
  billing: { code: string; units: number; reason: string };
  warnings: string[];
};

export type DraftResponse = DraftNote & { masked_input: string; masked_note: DraftNote };

export class DraftApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function callDraftApi(input: {
  text: string;
  client_name: string;
  minutes: number | null;
}): Promise<DraftResponse> {
  const res = await fetch(`${process.env.NOTEDRAFT_API_URL}/draft-note`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-api-key": process.env.NOTEDRAFT_API_KEY! },
    body: JSON.stringify(input),
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : "Drafting failed. Try again.";
    throw new DraftApiError(res.status, detail);
  }
  return res.json();
}