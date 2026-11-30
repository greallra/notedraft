# NoteDraft

Turns rough ABA therapy session notes into an insurance-ready clinical note: SOAP note, data table and billing code.
A one-day portfolio project. **Demo only, not HIPAA-compliant: use made-up data only, never real patient data.**

The full plan is in `PLAN.md` (architecture, contracts, evals, payments, build order). Read it before starting a new step.

## Layout

- `api/`: Python 3.12 service (FastAPI + Mangum on AWS Lambda). Package is `api/notedraft/`, tests in `api/tests/`.
- `web/`: Next.js (App Router, TypeScript, Tailwind), pnpm. Clerk, Neon + Drizzle, mock payments.
- `evals/`: 25 made-up cases in `evals/cases/`, runner `evals/run.py`, results in `evals/results/`.
- `mcp/server.py`: MCP server with one tool, `draft_note`, calling the API.
- `infra/`: Terraform for the Lambda, Function URL, IAM role, log group and SSM secrets.

Some of these folders don't exist yet; follow the build order in `PLAN.md` section 6.

## Commands

```bash
# Python API (always from api/, always through uv)
cd api
uv sync                                    # install from uv.lock
uv add <pkg>  /  uv add --dev <pkg>        # add dependencies (never pip install)
uv run pytest                              # tests
uv run uvicorn notedraft.app:app --reload  # run locally on :8000

# Evals (from the repo root)
uv run --project api python evals/run.py          # all 25 cases, writes evals/results/latest.json
uv run --project api python evals/run.py --fast   # 5 cases, for quick checks

# Web
cd web
pnpm dev     # localhost:3000
pnpm lint
pnpm build
```

## Rules

- **Never log unmasked text.** Logs hold request ids, lengths, timings and scores only, never note text or names.
- **Only masked text goes to the model** (Claude or Groq). `mask.py` runs before any model call; the database stores
  the masked version.
- **Prompt changes need an eval run.** After editing `api/notedraft/prompt.py`, run the evals and report the score
  before and after. Don't merge a change that drops the overall score below the CI threshold (90%).
- **Billing codes only from `codes.py`.** Never hard-code a CPT code or unit rule anywhere else, including the prompt.
- **Use only made-up data** in tests, eval cases, fixtures and examples.
- **Secrets stay out of git.** Anthropic key, API key and `PAYMENTS_WEBHOOK_SECRET` live in SSM / Vercel env vars,
  locally in `.env` files (ignored).
- **Payments go through `PaymentProvider`.** Webhook handling stays provider-agnostic; nothing outside
  `web/lib/payments/` knows whether the provider is mock or Stripe.
- Model: `claude-opus-5-5` with structured JSON output (production). `MODEL_PROVIDER=groq` switches the app and the
  evals to `openai/gpt-oss-120b` on Groq's free tier for development; all model calls go through
  `api/notedraft/llm.py`. Groq eval results go to `evals/results/latest-groq.json` and aren't comparable with
  Claude's `latest.json`.

## Next.js

@web/AGENTS.md
