"""draft_note with a fake Claude client: no network, no API key needed."""

import json
from types import SimpleNamespace

import pytest

from notedraft.draft import DraftError, draft_note
from notedraft.llm import strict_schema
from notedraft.prompt import NoteDraft


class FakeClient:
    """Stands in for anthropic.Anthropic: records the request and returns a canned answer."""

    def __init__(self, note: dict | None, stop_reason: str = "end_turn"):
        self.sent: dict = {}
        parsed = NoteDraft.model_validate(note) if note else None
        response = SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed)

        def parse(**kwargs):
            self.sent = kwargs
            return response

        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=parse))


def make_note(code="97153", units=3, session_minutes=45, objective="[CLIENT] mands 8/10 independently."):
    return {
        "soap": {
            "subjective": "Caregiver reported [CLIENT] slept well.",
            "objective": objective,
            "assessment": "Progress toward requesting goal.",
            "plan": "Continue current treatment plan.",
        },
        "data": [{"goal": "Requesting (mands)", "result": "8/10 (80%) independent"}],
        "billing": {"code": code, "units": units, "reason": "Technician-delivered treatment"},
        "session_minutes": session_minutes,
        "warnings": [],
    }


TEXT = "45 min w/ Jamie on 3/5/2024. mands 8/10 indep. Mom 555-123-4567."


def test_only_masked_text_is_sent_to_the_model():
    client = FakeClient(make_note())
    draft_note(TEXT, "Jamie", 45, client=client)

    sent = client.sent["messages"][0]["content"]
    for secret in ["Jamie", "3/5/2024", "555-123-4567"]:
        assert secret not in sent
    assert "8/10" in sent


def test_response_is_unmasked_and_masked_copies_are_kept():
    result = draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note()))

    assert result["soap"]["objective"] == "Jamie mands 8/10 independently."
    assert result["masked_note"]["soap"]["objective"] == "[CLIENT] mands 8/10 independently."
    assert "Jamie" not in result["masked_input"]
    assert result["billing"] == {"code": "97153", "units": 3, "reason": "Technician-delivered treatment"}
    assert result["warnings"] == []


def test_disallowed_code_is_rejected():
    with pytest.raises(DraftError, match="90837"):
        draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note(code="90837")))


def test_wrong_units_are_corrected_with_a_warning():
    result = draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note(units=4)))

    assert result["billing"]["units"] == 3
    assert any("corrected from 4 to 3" in w for w in result["warnings"])


def test_minutes_from_notes_used_when_form_is_blank():
    result = draft_note(TEXT, "Jamie", None, client=FakeClient(make_note(units=3, session_minutes=45)))

    assert result["billing"]["units"] == 3
    assert any("taken from the notes" in w for w in result["warnings"])


def test_no_length_anywhere_gives_a_warning():
    result = draft_note("mands 8/10", "Jamie", None, client=FakeClient(make_note(session_minutes=None)))

    assert any("could not be checked" in w for w in result["warnings"])


def test_unknown_placeholder_in_output_gives_a_warning():
    note = make_note(objective="[CLIENT] seen on [DATE_7].")  # model invented a placeholder we never made
    result = draft_note(TEXT, "Jamie", 45, client=FakeClient(note))

    assert any("placeholder" in w for w in result["warnings"])


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_unusable_model_answers_raise(stop_reason):
    with pytest.raises(DraftError):
        draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note(), stop_reason=stop_reason))


# --- MODEL_PROVIDER=groq ---


class FakeGroq:
    """Stands in for groq.Groq: records the request and returns the note as JSON text, like the real API."""

    def __init__(self, note: dict, finish_reason: str = "stop"):
        self.sent: dict = {}
        message = SimpleNamespace(content=json.dumps(note))
        response = SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)])

        def create(**kwargs):
            self.sent = kwargs
            return response

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def test_default_provider_is_claude():
    result = draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note()))
    assert result["model"] == "claude-opus-5-5"


def test_groq_provider_gets_only_masked_text_and_same_rules(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "groq")
    groq_client = FakeGroq(make_note(units=9))  # wrong units: our rule must still correct them
    result = draft_note(TEXT, "Jamie", 45, client=groq_client)

    assert result["model"] == "openai/gpt-oss-120b"
    sent = groq_client.sent["messages"][1]["content"]
    for secret in ["Jamie", "3/5/2024", "555-123-4567"]:
        assert secret not in sent
    assert result["soap"]["objective"] == "Jamie mands 8/10 independently."  # unmasked like the Claude path
    assert result["billing"]["units"] == 3
    assert any("corrected from 9 to 3" in w for w in result["warnings"])


def test_groq_cut_off_reply_is_a_draft_error(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "groq")
    with pytest.raises(DraftError, match="cut off"):
        draft_note(TEXT, "Jamie", 45, client=FakeGroq(make_note(), finish_reason="length"))


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    with pytest.raises(ValueError, match="MODEL_PROVIDER"):
        draft_note(TEXT, "Jamie", 45, client=FakeClient(make_note()))


def test_strict_schema_meets_groq_rules():
    """Strict mode: every object lists all its fields as required and sets additionalProperties false; no $refs."""

    def walk(node):
        if isinstance(node, dict):
            assert "$ref" not in node
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    schema = strict_schema(NoteDraft)
    walk(schema)
    assert schema["properties"]["billing"]["properties"]["code"]["enum"] == ["97151", "97153", "97155", "97156"]
