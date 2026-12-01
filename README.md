# NoteDraft

**Rough ABA therapy session notes → an insurance-ready clinical note in seconds: a SOAP note, a data table and a
billing code with checked units, without sending the client's name to the AI.**

**Live demo:** https://notedraft-beta.vercel.app/ · sign up with Google or email, 5 free notes.

> **Demo only. Not HIPAA-compliant.** Use made-up data, never real patient information. See [Privacy](#privacy).

![Drafting a note](assets/demo.gif)

```
45 min w/ Jamie at home. mands 8/10 indep, tacts 6/10 w/ gestural prompt.
2 episodes of flopping during transitions, redirected w/ first-then board. Mom present last 10 min.
```

becomes a SOAP note (Subjective, Objective, Assessment, Plan), a data table (`Mands | 8/10 (80%) independent`, …) and
`97153 × 3 units`, with warnings for anything a reviewer should check.

---

## Why

ABA technicians write a note for every session, often 4–6 a day, usually unpaid after hours. Those notes decide
whether the clinic gets paid: insurers audit them, and a vague assessment or a code whose units don't match the
session length gets a claim denied or clawed back. NoteDraft writes the draft; plain code enforces the billing rules;
the clinician reviews and signs.

## Architecture

```mermaid
flowchart LR
    U[Therapist<br/>browser] --> W[Next.js app<br/>Vercel · Clerk sign-in]
    W -- "POST /draft-note<br/>x-api-key, server-side" --> L[Python API<br/>AWS Lambda + Function URL]
    W -- "checkout" --> P{{PaymentProvider<br/>mock now · Stripe later}}
    P -- "signed webhook: add credits" --> W
    W <--> DB[(Neon Postgres<br/>users · notes · payment_events)]
    L -- "masked text only" --> C[Claude API<br/>or Groq for dev]
    L -- "secrets at cold start" --> S[SSM Parameter Store]
    L -- "logs, no note text" --> CW[CloudWatch]
    M[MCP server<br/>draft_note] --> L
```

**One request (`/draft-note`):**

1. Next.js checks the session (Clerk) and credits, then calls the Lambda **server-side** with `x-api-key`; the browser
   never sees the key.
2. The API **masks** the client's name and other identifiers (see [Privacy](#privacy)).
3. The model returns **structured JSON** that must match a Pydantic schema; the billing code is constrained to an
   enum built from `codes.py`.
4. The API **validates**: the code must be allowed, and the **units are recalculated** from the session length (15-min
   units, 8-minute rule) and corrected with a warning if the model got them wrong.
5. The note is **unmasked for the response only**. Next.js stores the **masked** version and takes one credit, in one
   transaction, only after a successful note.

| Part  | Stack                                                                                                       |
| ----- | ----------------------------------------------------------------------------------------------------------- |
| Web   | Next.js 16 (App Router), React 19, Tailwind 4, Clerk, Drizzle + Neon Postgres, on Vercel                    |
| API   | Python 3.12, FastAPI + Mangum on AWS Lambda (arm64), Pydantic, Anthropic SDK (`claude-opus-5-5`)            |
| Infra | Terraform: Lambda, public Function URL, least-privilege IAM role, log group (14-day retention), SSM secrets |
| CI    | GitHub Actions: ruff + pytest, lint + tests + build, evals on PRs that touch the model path                 |

## Evals

25 made-up sessions in [`evals/cases/`](evals/cases), each with an answer key, run by [`evals/run.py`](evals/run.py):

| Check                                                                  | How                                                                              |
| ---------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| All four SOAP sections present                                         | rule                                                                             |
| Expected numbers copied exactly (`8/10` stays `8/10`)                  | rule                                                                             |
| Billing code and units correct                                         | rule                                                                             |
| **No PHI sent to the model** (names, dates, phones in the masked text) | rule                                                                             |
| **No invented facts**                                                  | Claude as judge, sees only masked text, returns the unsupported claims as a list |
| Expected facts covered                                                 | Claude as judge                                                                  |

The cases include the edge cases that break notes in practice: missing session length, the form and the notes
disagreeing, a date of birth and a parent's phone number, a sibling named in the notes, a caregiver wondering about a
diagnosis, notes too vague to support any numbers, heavy shorthand, an 8-minute remainder.

CI runs the full set on every PR that changes `api/notedraft/**` or `evals/**` and **fails below 90%**; the score
table lands on the run's summary page. A Claude Code hook also runs the 5-case `--fast` set whenever the prompt is
edited.

**Results**

| Check             | Baseline (Claude) | After (PR #1) |
| ----------------- | ----------------- | ------------- |
| soap_sections     | 25/25             | 25/25         |
| numbers           | 25/25             | 25/25         |
| billing           | 25/25             | 25/25         |
| no_phi            | 24/25             | **25/25**     |
| no_invented_facts | 21/25             | 23/25         |
| facts_covered     | 24/24             | 23/24         |
| **overall**       | **96.6%**         | **98%**       |

**What the evals found and what changed:**

- **A sibling's name reached the model** (case-20: "sister Mia"). Masking only knew the client's name. Names introduced
  by a relationship word ("sister Mia", "dad Tom") now become `[PERSON_n]` → `no_phi` 24/25 → **25/25**.
- **Invented Assessment and Plan content** was the weak check: plans the notes never stated ("continue the updated
  behavior plan…"), causes ("affected by illness"), the provider's role guessed from the billing code. One prompt rule
  limits Assessment and Plan to what the notes show and makes Plan "Not documented." when no next steps are given.

The "after" run is on Groq's `gpt-oss-120b` (the Anthropic account ran out of credits mid-project; one env var,
`MODEL_PROVIDER`, switches the app and the evals), so it isn't a same-model comparison. The `no_phi` gain is
model-independent: masking happens before any model call.

## Privacy

**What's masked before any model call** ([`api/notedraft/mask.py`](api/notedraft/mask.py)):

- the client's name, everywhere and in any case → `[CLIENT]`
- other people introduced by a relationship word ("sister Mia", "grandma's friend Rosa-Lee") → `[PERSON_n]`
- dates with a year or a month name → `[DATE_n]` (session data like `8/10` is deliberately left alone)
- phone numbers → `[PHONE_n]`, emails → `[EMAIL_n]`, ID numbers of 6+ digits → `[ID_n]`

**What's stored:** the masked input and the masked note (Neon), the billing code, credits and payment events.
**What isn't:** the unmasked note (it goes back to the browser only) and note text in any log. Logs hold request ids,
lengths, timings and model names.

**Why it's not HIPAA-compliant**, and what production would need:

- **BAAs** (business associate agreements) with every service that touches PHI: the model provider, AWS, Vercel,
  Neon, Clerk.
- **Masking is pattern-based**, not a guarantee: a name not introduced by a relationship word ("Priya (Theo's mom)")
  gets through. Production would add NER-based detection and treat masking as defence in depth, not the boundary.
- **Audit logs** of who viewed or drafted which note, **access controls** per clinic and role, **encryption at rest**
  with managed keys, retention and deletion policies, and a security review.

## Payments

Mocked, but shaped exactly like Stripe Checkout, so Stripe is one new file plus env vars
([`web/lib/payments/`](web/lib/payments)).

```ts
interface PaymentProvider {
  createCheckout(input: {
    userId: string;
    pack: "notes_20";
  }): Promise<{ url: string }>;
  parseWebhook(req: Request): Promise<PaymentEvent>; // verifies the signature or throws
}
```

- **Buy** → a signed checkout session → the mock checkout page → **Pay (test)** sends a **real HTTP POST** to
  `/api/payments/webhook`, signed `t=…,v1=<HMAC-SHA256>` like `Stripe-Signature`, refused if older than 5 minutes.
- **Credits are added only by the webhook**, never by the button or the success page.
- **Exactly once:** the event id is the primary key of `payment_events`; recording the event and adding the credits
  is a single SQL statement, so a replayed webhook changes nothing.
- `pnpm mock-webhook` sends good, replayed, tampered and expired events by hand, like `stripe trigger`.

**Adding Stripe:** `stripe.ts` implements the same interface (`checkout.sessions.create`,
`webhooks.constructEvent`), `PAYMENTS=stripe`, and Stripe points at the same webhook route. The route, the SQL and the
billing page don't change.

## AI tooling

- **[`CLAUDE.md`](CLAUDE.md):** the project's rules for AI coding agents: never log unmasked text, billing codes only
  from `codes.py`, made-up data only, prompt changes need an eval run.
- **Hook** ([`.claude/settings.json`](.claude/settings.json)): after any edit to `prompt.py`, Claude Code runs the
  fast evals and gets the score back, so the eval rule can't be skipped.
- **Skill** ([`add-note-template`](.claude/skills/add-note-template/SKILL.md)): the playbook for adding another
  therapy (speech, OT): codes and unit rules (timed vs untimed), prompt section, 5 eval cases, form.
- **MCP server** ([`mcp/server.py`](mcp/server.py)): one tool, `draft_note`, so Claude Code or Claude Desktop can
  draft notes through the same masked API.

## Production notes

- **Lambda for the demo** (free tier, scales to zero). In production I'd run the API on **ECS Fargate** with **RDS**,
  so long model calls aren't bound by Lambda's limits and the database sits in the same VPC, and use **Temporal** if
  drafting became one step of a longer billing workflow (review → sign → submit claim → handle denials).
- Terraform state is local for the demo; in a team it'd live in S3 with locking, and CI would deploy with OIDC
  instead of stored keys.
- Clerk runs a development instance on `*.vercel.app`; production needs an owned domain.

## Run it locally

Prerequisites: Python 3.12 via [uv](https://docs.astral.sh/uv/), Node 22.18+, pnpm, a Neon database, a Clerk app,
and an Anthropic (or Groq) API key.

```bash
# API
cd api
cp .env.example .env              # ANTHROPIC_API_KEY or GROQ_API_KEY + MODEL_PROVIDER, NOTEDRAFT_API_KEY
uv sync
uv run pytest                     # 84 tests, no API calls (fake clients)
uv run --env-file .env uvicorn notedraft.app:app --reload     # :8000

# Web
cd web
cp .env.example .env.local        # Clerk keys, DATABASE_URL, NOTEDRAFT_API_URL=http://localhost:8000, NOTEDRAFT_API_KEY
pnpm install
pnpm drizzle-kit migrate
pnpm test && pnpm dev             # :3000

# Evals (repo root; real model calls)
uv run --project api --env-file api/.env python evals/run.py --fast   # 5 cases
uv run --project api --env-file api/.env python evals/run.py          # all 25, fails below 90%

# Deploy the API
infra/build.sh && terraform -chdir=infra apply
```
