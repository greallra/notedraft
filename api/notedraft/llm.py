"""One structured-output call, on whichever provider MODEL_PROVIDER picks.

    MODEL_PROVIDER=anthropic   (default) claude-opus-5-5, the production model
    MODEL_PROVIDER=groq        openai/gpt-oss-120b on Groq's free tier, for development without Anthropic credits

It's an explicit choice made once in .env, never a silent fallback, so every note and every eval run comes from one
known model. Callers only see `complete()`: same system prompt, same masked content, same Pydantic object back.
"""

import copy
import os
from functools import cache
from typing import Any

import anthropic
import groq
from pydantic import BaseModel, ValidationError

MODELS = {"anthropic": "claude-opus-5-5", "groq": "openai/gpt-oss-120b"}


class ModelOutputError(Exception):
    """The model answered, but the answer can't be used. The message is safe to show: it never contains note text."""


def provider() -> str:
    # Read on every call (not once at import), so tests and scripts can change it.
    name = os.environ.get("MODEL_PROVIDER", "anthropic")
    if name not in MODELS:
        raise ValueError(f"MODEL_PROVIDER must be one of {list(MODELS)}, not {name!r}")
    return name


def current_model() -> str:
    return MODELS[provider()]


# @cache: build each client once, on first use, so the app loads without either API key.
@cache
def _anthropic_client() -> anthropic.Anthropic:
    return anthropic.Anthropic()


@cache
def _groq_client() -> groq.Groq:
    # The SDK retries 429s itself, waiting as long as Groq's retry-after header says. The free tier's tokens-per-minute
    # limit is tight, so the evals raise this (GROQ_MAX_RETRIES) and wait rather than fail.
    return groq.Groq(max_retries=int(os.environ.get("GROQ_MAX_RETRIES", "2")))


def complete[T: BaseModel](
    system: str,
    content: str,
    output: type[T],
    *,
    effort: str = "medium",
    client: Any = None,
) -> T:
    """Send one request and return the answer as an `output` object. `client` lets tests pass a fake."""
    if provider() == "groq":
        return _ask_groq(system, content, output, client or _groq_client())
    return _ask_claude(system, content, output, effort, client or _anthropic_client())


def _ask_claude[T: BaseModel](
    system: str, content: str, output: type[T], effort: str, client: anthropic.Anthropic
) -> T:
    # parse() (not create()) makes the reply match the `output` class and hands it back as an object.
    # It's under .beta because the fallbacks feature below is still in beta.
    response = client.beta.messages.parse(
        model=MODELS["anthropic"],
        max_tokens=16000,  # upper limit on reply length; a note is far shorter
        system=system,
        output_config={"effort": effort},  # how hard Claude thinks
        output_format=output,  # structured output: the reply must have exactly this shape
        # If Claude declines for policy reasons, the API retries on a fallback model inside the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
    )
    # stop_reason says why Claude stopped. Normal is "end_turn" (finished).
    # "refusal" = declined even after the fallback; "max_tokens" = ran out of room, so the JSON is incomplete.
    if response.stop_reason == "refusal":
        raise ModelOutputError("The model declined to draft this note. Try rephrasing the session notes.")
    if response.stop_reason == "max_tokens":
        raise ModelOutputError("The note was cut off before it was finished. Try shorter session notes.")
    if response.parsed_output is None:
        raise ModelOutputError("The model did not return a usable note.")
    return response.parsed_output


def _ask_groq[T: BaseModel](system: str, content: str, output: type[T], client: groq.Groq) -> T:
    # Groq's API is OpenAI-shaped: the system prompt is the first message, and structured output is a JSON schema.
    # strict=True uses constrained decoding, so the reply is guaranteed to match the schema.
    response = client.chat.completions.create(
        model=MODELS["groq"],
        max_completion_tokens=16000,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": output.__name__, "strict": True, "schema": strict_schema(output)},
        },
    )
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise ModelOutputError("The note was cut off before it was finished. Try shorter session notes.")
    # Groq returns JSON text, not an object; validating turns it into the same object Claude's path returns.
    try:
        return output.model_validate_json(choice.message.content or "")
    except ValidationError as e:
        raise ModelOutputError("The model did not return a usable note.") from e


@cache  # the schema never changes for a given class, so build it once
def strict_schema(output: type[BaseModel]) -> dict[str, Any]:
    """The class's JSON schema in the form Groq's strict mode requires.

    Strict mode needs every field listed in `required` and `additionalProperties: false` on every object. Pydantic
    also puts nested models in `$defs` and points to them with `$ref`; those are inlined so the schema is one
    self-contained tree.
    """
    schema = output.model_json_schema()
    defs = schema.pop("$defs", {})

    def fix(node: Any) -> Any:
        if isinstance(node, list):
            return [fix(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:  # "#/$defs/Soap" -> the Soap schema itself
            return fix(copy.deepcopy(defs[node["$ref"].split("/")[-1]]))
        node = {k: fix(v) for k, v in node.items()}
        if node.get("type") == "object" and "properties" in node:
            node["required"] = list(node["properties"])
            node["additionalProperties"] = False
        return node

    return fix(schema)
