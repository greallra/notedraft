"use client";

import Link from "next/link";
import { useActionState, useState } from "react";
import { draftNote, type DraftState } from "./actions";
import { NoteView } from "./note-view";

const MAX_CHARS = 2000;

const field =
  "w-full rounded-lg border border-line bg-raised px-3 py-2 text-sm text-fg placeholder:text-muted/60 " +
  "focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/40 disabled:opacity-60";
const label = "mb-1.5 block text-sm font-medium text-fg";
const card = "rounded-xl border border-line bg-surface p-6";

export function NoteForm({ credits }: { credits: number }) {
  const [state, action, pending] = useActionState<DraftState, FormData>(draftNote, {});
  const left = state.credits ?? credits;

  // Controlled fields: React resets uncontrolled forms after an action, which would wipe the therapist's notes.
  const [clientName, setClientName] = useState("");
  const [minutes, setMinutes] = useState("");
  const [text, setText] = useState("");

  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <form action={action} className={`${card} flex flex-col gap-5`}>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="client_name" className={label}>
              Client first name
            </label>
            <input
              id="client_name"
              name="client_name"
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              maxLength={50}
              placeholder="Jamie"
              autoComplete="off"
              className={field}
            />
          </div>
          <div>
            <label htmlFor="minutes" className={label}>
              Session length <span className="font-normal text-muted">(minutes)</span>
            </label>
            <input
              id="minutes"
              name="minutes"
              type="number"
              min={1}
              max={480}
              value={minutes}
              onChange={(e) => setMinutes(e.target.value)}
              placeholder="45"
              className={field}
            />
          </div>
        </div>

        <div>
          <div className="flex items-baseline justify-between">
            <label htmlFor="text" className={label}>
              Session notes
            </label>
            <span className={`text-xs ${text.length > MAX_CHARS * 0.9 ? "text-amber-300" : "text-muted"}`}>
              {text.length} / {MAX_CHARS}
            </span>
          </div>
          <textarea
            id="text"
            name="text"
            rows={12}
            maxLength={MAX_CHARS}
            required
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="45 min w/ Jamie. mands 8/10 indep, tacts 6/10 w/ gestural prompt. mom present."
            className={`${field} resize-y font-mono leading-relaxed`}
          />
        </div>

        {state.error && (
          <p role="alert" className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {state.error}
          </p>
        )}

        <div className="flex items-center justify-between gap-4 border-t border-line pt-5">
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-medium ${
              left > 0 ? "bg-brand/15 text-brand-text ring-1 ring-brand/30" : "bg-red-500/10 text-red-300 ring-1 ring-red-500/30"
            }`}
          >
            {left} {left === 1 ? "credit" : "credits"} left
            {left < 1 && (
              <Link href="/billing" className="ml-2 font-semibold underline underline-offset-2">
                Buy more
              </Link>
            )}
          </span>
          <button
            type="submit"
            disabled={pending || left < 1}
            className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white shadow-lg shadow-brand/25 hover:bg-brand-hover disabled:cursor-not-allowed disabled:bg-raised disabled:text-muted disabled:shadow-none"
          >
            {pending && <span className="size-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />}
            {pending ? "Drafting…" : left < 1 ? "Out of credits" : "Draft note · 1 credit"}
          </button>
        </div>
      </form>

      <section className={`${card} min-h-80`} aria-live="polite">
        {pending ? <NoteSkeleton /> : state.note ? <NoteView note={state.note} /> : <EmptyState />}
      </section>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex h-full min-h-68 flex-col items-center justify-center text-center">
      <div className="grid size-10 place-items-center rounded-full bg-brand/15 text-brand-text ring-1 ring-brand/30">✎</div>
      <p className="mt-3 font-medium text-fg">Your note will appear here</p>
      <p className="mt-1 max-w-xs text-sm text-muted">
        A SOAP note, a data table and a billing code, ready to review and copy.
      </p>
    </div>
  );
}

function NoteSkeleton() {
  return (
    <div className="flex animate-pulse flex-col gap-6" aria-label="Drafting note">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="flex flex-col gap-2">
          <div className="h-3 w-24 rounded bg-brand/30" />
          <div className="h-3 w-full rounded bg-raised" />
          <div className="h-3 w-4/5 rounded bg-raised" />
        </div>
      ))}
    </div>
  );
}
