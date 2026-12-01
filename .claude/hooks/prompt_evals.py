"""Claude Code hook: after an edit to api/notedraft/prompt.py, run the fast evals and hand the score to Claude.

Wired up in .claude/settings.json as a PostToolUse hook on Edit|Write. Claude Code runs it after every edit or write,
passing the event as JSON on stdin. Edits to any other file exit immediately, so the hook costs nothing for them.

This enforces the CLAUDE.md rule "prompt changes need an eval run": Claude can't change the prompt without seeing
what the change did to the score.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

PROMPT = "api/notedraft/prompt.py"

event = json.load(sys.stdin)
file_path = event.get("tool_input", {}).get("file_path", "")  # always absolute for Edit and Write
if not file_path.endswith(PROMPT):
    sys.exit(0)  # not the prompt: nothing to do

root = Path(os.environ.get("CLAUDE_PROJECT_DIR", Path(__file__).resolve().parents[2]))
env_file = root / "api" / ".env"
cmd = ["uv", "run", "--project", "api"]
if env_file.exists():
    cmd += ["--env-file", str(env_file)]  # the model keys (and MODEL_PROVIDER) the evals need
cmd += ["python", "evals/run.py", "--fast"]

run = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)  # a low score is a result, not a crash
# The score table and any failing cases; the first lines are setup noise.
table = run.stdout[run.stdout.find("check") :] if "check" in run.stdout else run.stdout + run.stderr

message = (
    f"{PROMPT} changed, so the fast evals ran (5 cases, `evals/run.py --fast`):\n\n{table.strip()}\n\n"
    "Report this score to the user, compare it with evals/results/baseline.json, and run the full evals "
    "before this change is merged (CLAUDE.md: prompt changes need an eval run)."
)

# PostToolUse: additionalContext is added to what Claude sees after the edit. The edit itself has already happened.
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
