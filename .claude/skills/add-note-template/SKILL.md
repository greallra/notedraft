---
name: add-note-template
description: Add a note type for another therapy (speech, occupational, physical) to NoteDraft — billing codes, unit rules, a prompt section and 5 eval cases. Use when the user asks to support a new therapy, discipline or note template, or to draft notes for anything other than ABA.
---

# Add a note template for a new therapy

NoteDraft drafts ABA notes today. A new therapy touches the same layers ABA does: billing codes, the prompt, the
request, the evals and the form. Follow the steps in order; each step has a check.

## Ground rules (from CLAUDE.md)

- **Billing codes only in `api/notedraft/codes.py`.** Never write a CPT code or unit rule in the prompt, the web app
  or a test fixture other than by importing from `codes.py`.
- **Only masked text goes to the model.** The new path must go through `mask_phi` exactly like ABA.
- **Made-up data only** in eval cases and tests.
- **Prompt changes need an eval run**, and ABA's score must not drop. The PostToolUse hook runs `--fast` after every
  edit to `prompt.py`; you still run the full evals before finishing.

## Before writing code: confirm with the user

1. The therapy and its **codes**, each with its **unit rule**. Codes differ in how they're billed:
   - **timed** codes are billed in 15-minute units with the 8-minute rule (like all ABA codes);
   - **untimed** codes are billed once per session regardless of length (common for evaluations, and for some
     treatment codes such as speech-language treatment).
   Ask the user to confirm the code list against current CPT and payer guidance. Never invent a code.
2. What the **data table** holds for this therapy (e.g. speech: accuracy % per target sound; OT: assist level per
   task; PT: sets × reps, range of motion).
3. Typical **shorthand** in this therapy's notes, for the prompt's expansion list.

## Steps

### 1. Codes and unit rules — `api/notedraft/codes.py`

- Group codes by therapy, e.g. `CODES: dict[str, dict[str, str]] = {"aba": {...}, "speech": {...}}`, and record
  each code's unit rule (timed vs untimed).
- `is_allowed(code, therapy)` and `units_for(minutes, code)`: an untimed code is always 1 unit.
- Keep ABA's behaviour identical. **Check:** `uv run pytest tests/test_codes.py`, plus new tests for the new codes,
  including an untimed one.

### 2. The request — `api/notedraft/schemas.py`, `app.py`, `draft.py`

- Add `therapy: Literal["aba", <new>] = "aba"` to `DraftRequest`; the default keeps existing clients working.
- Pass it through `draft_note(...)` to the prompt, the allowed-code check and `_check_units`.

### 3. The prompt — `api/notedraft/prompt.py`

- Split `SYSTEM_PROMPT` into the **shared rules** (facts only, numbers copied exactly, placeholders kept, no
  diagnosis, Assessment/Plan limits, warnings) and a **therapy section** (what the session is, its data format, its
  shorthand, its code list built from `codes.py`). `build_system_prompt(therapy)` joins them.
- The billing `enum` in the output schema must list only the chosen therapy's codes.
- The hook runs the fast evals when you save. Report the score to the user.

### 4. Five eval cases — `evals/cases/case-<therapy>-01.json` … `-05.json`

Same format as the ABA cases, plus `"therapy": "<new>"`. Cover:
1. a normal session with clear data;
2. an evaluation (untimed code, if the therapy has one);
3. missing session length;
4. PHI: a parent's name after a relationship word, a date and a phone number;
5. vague notes that tempt the model to invent numbers.

Check every answer key by hand: the code, the units (with the right rule), `numbers` copied exactly from `input`,
every `must_not_contain` value present in `input`. In `evals/run.py`, pass `case.get("therapy", "aba")` to
`draft_note`.

### 5. The web form — `web/`

- A therapy select in `app/notes/note-form.tsx`; `therapy` in the zod schema in `actions.ts` and in `callDraftApi`
  (`lib/api.ts`). The note view needs no change: the note shape is the same.

### 6. Finish

- `cd api && uv run ruff check && uv run pytest`, `cd web && pnpm lint && pnpm build`.
- **Full evals**: `uv run --project api --env-file api/.env python evals/run.py`. Report per-check rates for ABA
  (must not drop below the baseline) and for the new cases.
- Summarise for the user: the codes and unit rules added, the eval scores before and after, and anything they should
  verify (code list, payer rules).
