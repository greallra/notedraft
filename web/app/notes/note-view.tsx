"use client";

import { useState } from "react";
import type { DraftNote } from "@/lib/api"; // type-only import: erased at build, so server-only code isn't bundled

const SOAP_SECTIONS = [
  ["subjective", "Subjective"],
  ["objective", "Objective"],
  ["assessment", "Assessment"],
  ["plan", "Plan"],
] as const;

const heading = "text-xs font-semibold uppercase tracking-wider text-muted";

export function NoteView({ note }: { note: DraftNote }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(toPlainText(note));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <article className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold tracking-tight">Clinical note</h2>
        <button
          type="button"
          onClick={copy}
          className="rounded-lg border border-line bg-raised px-3 py-1.5 text-sm font-medium text-fg hover:border-brand/60"
        >
          {copied ? "✓ Copied" : "Copy note"}
        </button>
      </div>

      {note.warnings.length > 0 && (
        <div role="status" className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
          <p className="font-semibold">Check before use</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {note.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-col gap-5">
        {SOAP_SECTIONS.map(([key, label]) => (
          <section key={key} className="border-l-2 border-brand pl-4">
            <h3 className={heading}>{label}</h3>
            <p className="mt-1 whitespace-pre-wrap leading-relaxed text-fg">{note.soap[key]}</p>
          </section>
        ))}
      </div>

      {note.data.length > 0 && (
        <section>
          <h3 className={heading}>Data</h3>
          <div className="mt-2 overflow-hidden rounded-lg border border-line">
            <table className="w-full text-left text-sm">
              <thead className="bg-raised text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Goal</th>
                  <th className="px-3 py-2 font-medium">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {note.data.map((row, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 text-fg">{row.goal}</td>
                    <td className="px-3 py-2 font-mono text-fg">{row.result}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-brand/30 bg-brand/10 p-4">
        <h3 className={heading}>Billing</h3>
        <div className="mt-2 flex items-baseline gap-3">
          <span className="rounded-md bg-brand px-2 py-0.5 font-mono text-lg font-semibold text-white">
            {note.billing.code}
          </span>
          <span className="text-sm text-fg">
            {note.billing.units} {note.billing.units === 1 ? "unit" : "units"} × 15 min
          </span>
        </div>
        <p className="mt-2 text-sm text-muted">{note.billing.reason}</p>
      </section>
    </article>
  );
}

function toPlainText(note: DraftNote): string {
  const soap = SOAP_SECTIONS.map(([key, label]) => `${label}:\n${note.soap[key]}`).join("\n\n");
  const data = note.data.map((r) => `- ${r.goal}: ${r.result}`).join("\n");
  const billing = `Billing: ${note.billing.code} x ${note.billing.units} (${note.billing.reason})`;
  return [soap, data && `Data:\n${data}`, billing].filter(Boolean).join("\n\n");
}
