"""Mask PHI before text goes to the model, and put it back afterwards.

mask_phi replaces the client's name with [CLIENT] and dates, phone numbers, emails and long ID numbers with
numbered placeholders ([DATE_1], [PHONE_1], ...). Other people's names are found when a relationship word comes
right before a capitalised word ("sister Mia", "dad Tom") and become [PERSON_1], [PERSON_2], ... The mapping it
returns lets unmask restore the originals in the model's output. Each distinct value gets one placeholder, so
"Jamie ... Jamie" and a repeated date stay consistent.

This is pattern-based, not a guarantee: it knows the client's name it is given, and other names only when a
relationship word introduces them ("Priya (Theo's mom)" is missed). It errs towards masking too much (a client called
"Will" also masks the word "will"). Session data such as "8/10" is deliberately left alone.
"""

import re

CLIENT = "[CLIENT]"

_MONTH = (
    r"(?:(?i:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|june?|july?|aug(?:ust)?"
    r"|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)|May)"  # "May" only capitalised: "may" is a verb
)
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_YEAR = r"\d{4}"

# Order matters: emails before anything that could match inside them, phones before IDs.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    (
        "PHONE",
        re.compile(
            r"(?:(?<![\w+])\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\b\d{3}[\s.-])\d{3}[\s.-]\d{4}\b"  # (555) 123-4567, 555.123.4567
            r"|\b\d{3}-\d{4}\b"  # 555-1234
        ),
    ),
    (
        "DATE",
        re.compile(
            r"\b\d{4}-\d{1,2}-\d{1,2}\b"  # 2024-03-05
            r"|\b\d{1,2}[/.-]\d{1,2}[/.-](?:\d{4}|\d{2})\b"  # 3/5/2024, 03-05-24 (needs a year, so 8/10 is safe)
            rf"|\b{_MONTH}\.?\s+{_DAY}(?:,?\s+{_YEAR})?\b"  # March 5, Mar 5th 2024
            rf"|\b{_DAY}\s+(?:of\s+)?{_MONTH}\.?(?:,?\s+{_YEAR})?\b"  # 5 March, 5th of March 2024
            rf"|\b{_MONTH}\.?,?\s+{_YEAR}\b"  # March 2024
        ),
    ),
    ("ID", re.compile(r"\b[A-Za-z]{0,3}\d{6,}\b")),  # MRN 12345678, A1234567
]

# Words that introduce another person by name: "sister Mia", "dad Tom", "teacher Ms Lee" (only "Ms" is caught).
_RELATION = (
    r"sister|brother|sibling|twin|mom|mum|mother|dad|father|parent|stepmom|stepmum|stepdad|grandma|grandmother"
    r"|grandpa|grandfather|nana|granny|aunt|auntie|uncle|cousin|nanny|babysitter|caregiver|guardian|friend|peer"
    r"|classmate|teacher|aide|para|therapist|rbt|bcba"
)
# The relationship word in any case (so "Sister Mia" at the start of a sentence counts), then a Capitalised word:
# a lowercase word after it ("mom present", "sister joined") is not a name.
_PERSON = re.compile(rf"\b(?i:{_RELATION})s?(?:'s)?\s+([A-Z][a-z]+(?:-[A-Z][a-z]+)?)\b")

PLACEHOLDER = re.compile(r"\[(?:CLIENT|(?:EMAIL|PHONE|DATE|ID|PERSON)_\d+)\]")


def mask_phi(text: str, client_name: str) -> tuple[str, dict[str, str]]:
    """Return the masked text and a mapping of placeholder -> original value."""
    mapping: dict[str, str] = {}

    for kind, pattern in _PATTERNS:
        seen: dict[str, str] = {}  # original value -> placeholder, so repeats share one

        def replace(match: re.Match[str], kind: str = kind, seen: dict[str, str] = seen) -> str:
            value = match.group(0)
            if value not in seen:
                seen[value] = f"[{kind}_{len(seen) + 1}]"
                mapping[seen[value]] = value
            return seen[value]

        text = pattern.sub(replace, text)

    name = client_name.strip()
    if name:
        text, count = re.subn(rf"\b{re.escape(name)}\b", CLIENT, text, flags=re.IGNORECASE)
        if count:
            mapping[CLIENT] = name

    # After the client's name, so the client is never also a [PERSON_n].
    for found in dict.fromkeys(_PERSON.findall(text)):  # dict.fromkeys: unique, in order of appearance
        placeholder = f"[PERSON_{sum(k.startswith('[PERSON_') for k in mapping) + 1}]"
        # Every occurrence, any case: "sister Mia ... took turns w/ Mia" masks both.
        text, count = re.subn(rf"\b{re.escape(found)}\b", placeholder, text, flags=re.IGNORECASE)
        if count:
            mapping[placeholder] = found

    return text, mapping


def unmask(text: str, mapping: dict[str, str]) -> str:
    """Put the original values back. Placeholders missing from the mapping are left as they are."""
    return PLACEHOLDER.sub(lambda m: mapping.get(m.group(0), m.group(0)), text)
