"""Allowed ABA billing codes and unit rules. The only place CPT codes live (see CLAUDE.md)."""

CODES: dict[str, str] = {
    "97151": "Behavior identification assessment, by the analyst (BCBA)",
    "97153": "Adaptive behavior treatment by protocol, delivered by a technician",
    "97155": "Adaptive behavior treatment with protocol modification, by the analyst (BCBA)",
    "97156": "Family adaptive behavior treatment guidance, by the analyst (BCBA), with caregivers",
}

UNIT_MINUTES = 15


def is_allowed(code: str) -> bool:
    return code in CODES


def units_for(minutes: int) -> int:
    """15-minute units with the 8-minute rule: a remainder of 8+ minutes adds a unit (45 -> 3, 23 -> 2, 7 -> 0)."""
    return minutes // UNIT_MINUTES + (1 if minutes % UNIT_MINUTES >= 8 else 0)
