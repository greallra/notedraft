"""Mask the notes, ask Claude for a structured note, check it against our rules, then unmask it for the response.

Only masked text is sent to the model. The result carries the unmasked note for the therapist, plus masked copies
(masked_input, masked_note) for Next.js to store, so the database never holds a real name.
"""

from functools import cache
from typing import Any

import anthropic

from notedraft.codes import is_allowed, units_for
from notedraft.mask import PLACEHOLDER, mask_phi, unmask
from notedraft.prompt import SYSTEM_PROMPT, NoteDraft

MODEL = "claude-opus-5-5"
EFFORT = "medium"  # Opus 5.5's default, set explicitly so a change is deliberate and goes through the evals


class DraftError(Exception):
    """The model's answer can't be used. The message is safe to show the user: it never contains note text."""


# @cache: build the client once, then reuse it on every later call.
@cache
def _default_client() -> anthropic.Anthropic:
    # Created on first use, not at import, so the app and tests load without ANTHROPIC_API_KEY.
    return anthropic.Anthropic()


# The `*` makes `client` keyword-only: callers must write client=..., so it can't be passed by position by mistake.
# Production leaves it out (real client); tests pass a fake one so no API call is made.
def draft_note(
    text: str, client_name: str, minutes: int | None, *, client: anthropic.Anthropic | None = None
) -> dict[str, Any]:
    # --- 1. Mask ---
    # "45 min w/ Jamie" -> "45 min w/ [CLIENT]", mapping = {"[CLIENT]": "Jamie"}.
    # From here on, only masked_input goes near Claude.
    masked_input, mapping = mask_phi(text, client_name)
    # `or`: use the test's fake client if one was passed, otherwise the real one.
    client = client or _default_client()

    # --- 2. Ask Claude ---
    # Label for the prompt: "45 minutes", or "not given on the form" when minutes is None.
    length = f"{minutes} minutes" if minutes else "not given on the form"
    # parse() (not create()) makes the reply match the NoteDraft class and hands it back as an object.
    # It's under .beta because the fallbacks feature below is still in beta.
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,  # upper limit on reply length; a note is far shorter
        system=SYSTEM_PROMPT,  # the rules from prompt.py
        output_config={"effort": EFFORT},  # how hard Claude thinks
        output_format=NoteDraft,  # structured output: the reply must have exactly this shape
        # If Claude declines for policy reasons, the API retries on a fallback model inside the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": f"Session length: {length}\n\nSession notes:\n{masked_input}"}],
    )

    # --- 3. Check the answer is usable ---
    # stop_reason says why Claude stopped. Normal is "end_turn" (finished).
    # "refusal" = declined even after the fallback; "max_tokens" = ran out of room, so the JSON is incomplete.
    # raise stops the function here; app.py turns DraftError into a 422 with this message.
    if response.stop_reason == "refusal":
        raise DraftError("The model declined to draft this note. Try rephrasing the session notes.")
    if response.stop_reason == "max_tokens":
        raise DraftError("The note was cut off before it was finished. Try shorter session notes.")
    # parsed_output is Claude's answer as a NoteDraft object, so we can write note.billing.code.
    note: NoteDraft | None = response.parsed_output
    if note is None:
        raise DraftError("The model did not return a usable note.")

    # --- 4. Validate against our rules ---
    # A code outside codes.py is an error, not a warning: we can't safely guess the right one.
    if not is_allowed(note.billing.code):
        raise DraftError(f"Billing code '{note.billing.code}' is not allowed.")

    # Fixes the units and adds warnings directly on `note` (in place), so nothing is returned.
    _check_units(note, minutes)

    # --- 5. Unmask and build the response ---
    # model_dump turns the object into a plain dict. include= drops session_minutes (only needed for the check above).
    # This is the masked copy that Next.js saves to the database.
    masked_note = note.model_dump(include={"soap", "data", "billing", "warnings"})
    # Builds new dicts/lists rather than editing masked_note, so the stored copy stays masked.
    unmasked = _unmask_all(masked_note, mapping)
    # A placeholder left after unmasking means Claude invented or altered one (e.g. [DATE_7] when only [DATE_1] exists).
    if _has_placeholder(unmasked):
        unmasked["warnings"].append("The note contains a placeholder that couldn't be filled in; check it before use.")

    # **unmasked copies soap, data, billing and warnings into the new dict; then the two masked copies are added.
    return {**unmasked, "masked_input": masked_input, "masked_note": masked_note}


def _check_units(note: NoteDraft, minutes: int | None) -> None:
    """Units are arithmetic, so our rule wins over the model's. Adds warnings to the note in place."""
    # The length Claude read from the notes (None if they don't say).
    stated = note.session_minutes
    # Form and notes disagree: trust the form, but tell the therapist.
    if minutes and stated and stated != minutes:
        note.warnings.append(f"The notes say {stated} minutes but the form says {minutes}; the form was used.")
    # Form left blank but the notes give a length: use it, and say where it came from.
    if not minutes and stated:
        note.warnings.append(f"Session length ({stated} min) was taken from the notes.")
    # The form if it has a value, otherwise the notes.
    length = minutes or stated

    # No length anywhere: nothing to check units against, so warn and stop.
    if not length:
        note.warnings.append("No session length given, so the billing units could not be checked.")
        return

    # Our calculation from codes.py; if Claude's number differs, overwrite it and say so.
    expected = units_for(length)
    if note.billing.units != expected:
        note.warnings.append(f"Billing units corrected from {note.billing.units} to {expected} for {length} minutes.")
        note.billing.units = expected


# Recursive: walks any mix of dicts and lists, unmasking every string it finds.
# Numbers (like billing units) are returned unchanged.
def _unmask_all(value: Any, mapping: dict[str, str]) -> Any:
    if isinstance(value, str):
        return unmask(value, mapping)
    if isinstance(value, list):
        return [_unmask_all(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: _unmask_all(v, mapping) for k, v in value.items()}
    return value


# Same recursive walk, but answers yes/no: is there a [SOMETHING] placeholder anywhere?
def _has_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        return bool(PLACEHOLDER.search(value))
    if isinstance(value, list):
        return any(_has_placeholder(v) for v in value)
    if isinstance(value, dict):
        return any(_has_placeholder(v) for v in value.values())
    return False
