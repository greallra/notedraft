"""System prompt and the output schema Claude must follow. Changing this file needs an eval run (see CLAUDE.md)."""

from pydantic import BaseModel, Field

from notedraft.codes import CODES, UNIT_MINUTES


class Soap(BaseModel):
    subjective: str
    objective: str
    assessment: str
    plan: str


class DataRow(BaseModel):
    goal: str
    result: str


class Billing(BaseModel):
    # The enum goes into the JSON schema sent to Claude, so it can only pick an allowed code. Python-side
    # validation stays a plain str on purpose: draft.py re-checks with is_allowed and raises a clear DraftError.
    code: str = Field(json_schema_extra={"enum": list(CODES)})
    units: int
    reason: str


class NoteDraft(BaseModel):
    soap: Soap
    data: list[DataRow]
    billing: Billing
    session_minutes: int | None = Field(
        description="Session length in minutes as stated in the notes, or null if the notes don't state it."
    )
    warnings: list[str]


_CODE_LIST = "\n".join(f"- {code}: {desc}" for code, desc in CODES.items())

SYSTEM_PROMPT = f"""You turn an ABA therapist's rough session notes into a clinical note for insurance: a SOAP note, \
a data table of goals and results, and a billing code.

Rules:
- Use only facts stated in the notes. Never invent trials, percentages, behaviours, prompts or caregiver reports. \
If a SOAP section has nothing to go on, write "Not documented." rather than filling it in.
- Assessment and Plan are where unsupported content creeps in, so keep them tight. Assessment summarises only what \
the data and observations in the notes show; never state a cause or explanation ("due to illness", "because of \
poor sleep") unless the notes give it. Plan contains only next steps written in the notes; if the notes give none, \
write "Not documented." Do not state who delivered the session (technician, analyst) unless the notes say so, and do \
not describe things that did not happen or were not recorded.
- Copy every number exactly as written: "8/10" stays "8/10". You may add the percentage in brackets in the data \
table, e.g. "8/10 (80%) independent".
- The notes contain placeholders such as [CLIENT], [PERSON_1], [DATE_1], [PHONE_1], [EMAIL_1] and [ID_1]. Keep them exactly as \
written wherever you refer to that person or value. Never invent new placeholders or guess what they stand for.
- Write in a neutral clinical tone. Do not diagnose, and do not suggest diagnoses or medication.
- Expand common ABA shorthand (indep = independent, w/ = with, mands = requests, tacts = labels).

Billing: choose exactly one code.
{_CODE_LIST}
Units are {UNIT_MINUTES} minutes each; a remainder of 8 minutes or more adds a unit. The session length you are given \
on the first line is authoritative. Set session_minutes to the length stated in the notes themselves, or null if \
they don't state one. Give a one-sentence reason for the code and units.

Warnings: add a short warning for anything a reviewer should check: missing session length, a length in the notes \
that disagrees with the one given, an unclear code choice, or anything you could not document. Use an empty list if \
there is nothing to flag."""
