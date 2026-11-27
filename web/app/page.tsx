import Link from "next/link";
import { Show, SignUpButton } from "@clerk/nextjs";

const STEPS = [
  {
    title: "Paste rough notes",
    body: "Shorthand is fine: “45 min w/ Jamie, mands 8/10 indep, tacts 6/10 w/ gestural prompt.”",
  },
  {
    title: "Names are masked first",
    body: "The client’s name, dates, phone numbers and emails are replaced before anything reaches the AI.",
  },
  {
    title: "Get an insurance-ready note",
    body: "A SOAP note, a data table and a billing code with units checked against the session length.",
  },
];

const primaryButton =
  "rounded-lg bg-brand px-5 py-2.5 font-medium text-white shadow-lg shadow-brand/25 hover:bg-brand-hover";

export default function Home() {
  return (
    <div className="relative flex-1 overflow-hidden">
      {/* Soft blue glow behind the heading */}
      <div
        aria-hidden
        className="pointer-events-none absolute -top-40 left-1/2 h-96 w-[48rem] -translate-x-1/2 rounded-full bg-brand/20 blur-3xl"
      />

      <div className="relative mx-auto flex w-full max-w-6xl flex-col px-6 py-20">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold uppercase tracking-wider text-brand-text">For ABA therapists</p>
          <h1 className="mt-3 text-4xl font-semibold tracking-tight sm:text-5xl">
            Session notes into clinical notes, in seconds.
          </h1>
          <p className="mt-5 text-lg text-muted">
            NoteDraft turns your rough session notes into a SOAP note, a data table and a billing code, without
            sending your client&apos;s name to the AI.
          </p>
          <div className="mt-8 flex items-center gap-4">
            <Show when="signed-in">
              <Link href="/notes" className={primaryButton}>
                Draft a note
              </Link>
            </Show>
            <Show when="signed-out">
              <SignUpButton>
                <button className={primaryButton}>Get started free</button>
              </SignUpButton>
              <span className="text-sm text-muted">5 free notes, no card needed</span>
            </Show>
          </div>
        </div>

        <ol className="mt-20 grid gap-6 sm:grid-cols-3">
          {STEPS.map((step, i) => (
            <li key={step.title} className="rounded-xl border border-line bg-surface p-6">
              <span className="grid size-8 place-items-center rounded-full bg-brand/15 text-sm font-semibold text-brand-text ring-1 ring-brand/30">
                {i + 1}
              </span>
              <h2 className="mt-4 font-semibold">{step.title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted">{step.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
