# /// script
# requires-python = ">=3.12"
# dependencies = ["mcp>=2.3,<3", "httpx>=0.28"]
# ///
"""NoteDraft as an MCP server: one tool, draft_note, that calls the deployed API.

An AI assistant (Claude Code, Claude Desktop, any MCP client) starts this script and talks to it over stdin/stdout.
The assistant sees a `draft_note` tool; calling it sends the notes to the NoteDraft API, which masks names, dates
and phone numbers before any model sees them, exactly as the web app does.

    uv run mcp/server.py      # uv reads the dependencies from the block above; no install step

Needs NOTEDRAFT_API_URL and NOTEDRAFT_API_KEY (see mcp/.env.example). Registered for Claude Code in .mcp.json.
"""

import os

import httpx
from mcp.server import MCPServer

server = MCPServer("notedraft")


@server.tool()
async def draft_note(text: str, client_name: str = "", minutes: int | None = None) -> str:
    """Turn rough ABA therapy session notes into an insurance-ready clinical note.

    Returns a SOAP note (subjective, objective, assessment, plan), a data table of goals and results, and a billing
    code with units, plus warnings a reviewer should check. The client's name, dates, phone numbers and emails are
    masked before any model sees them. Demo service: use made-up data only.

    Args:
        text: The session notes, shorthand is fine (max 2000 characters), e.g. "45 min w/ Jamie. mands 8/10 indep".
        client_name: The client's first name as it appears in the notes, so it can be masked.
        minutes: Session length in minutes, if known. Used to check the billing units.
    """
    url = os.environ.get("NOTEDRAFT_API_URL", "").rstrip("/")
    key = os.environ.get("NOTEDRAFT_API_KEY", "")
    if not url or not key:
        return "NoteDraft isn't configured: set NOTEDRAFT_API_URL and NOTEDRAFT_API_KEY (see mcp/.env.example)."

    async with httpx.AsyncClient(timeout=90) as client:  # a model call can take 20-40 s; Lambda allows 60
        res = await client.post(
            f"{url}/draft-note",
            headers={"x-api-key": key},
            json={"text": text, "client_name": client_name, "minutes": minutes},
        )
    if res.status_code != 200:
        # The API's own message ("Invalid or missing API key.", "Busy, try again shortly.", ...), never note text.
        detail = res.json().get("detail", res.text) if "json" in res.headers.get("content-type", "") else res.text
        return f"NoteDraft API error {res.status_code}: {detail}"

    return _as_markdown(res.json())


def _as_markdown(note: dict) -> str:
    """The note as readable Markdown, the same sections as the web app's note view."""
    soap = note["soap"]
    lines = [f"## {label}\n{soap[key]}" for key, label in _SOAP]
    if note["data"]:
        rows = "\n".join(f"| {r['goal']} | {r['result']} |" for r in note["data"])
        lines.append(f"## Data\n| Goal | Result |\n|---|---|\n{rows}")
    b = note["billing"]
    lines.append(f"## Billing\n**{b['code']}** × {b['units']} units (15 min each). {b['reason']}")
    if note["warnings"]:
        lines.append("## Check before use\n" + "\n".join(f"- {w}" for w in note["warnings"]))
    return "\n\n".join(lines)


_SOAP = [("subjective", "Subjective"), ("objective", "Objective"), ("assessment", "Assessment"), ("plan", "Plan")]


if __name__ == "__main__":
    server.run()  # stdio: the client starts this process and talks over stdin/stdout
