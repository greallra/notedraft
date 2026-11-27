"""Run the eval cases through draft_note, score each check, print a table and write results/latest.json.

    uv run --project api --env-file api/.env python evals/run.py          # all cases
    uv run --project api --env-file api/.env python evals/run.py --fast   # first 5, for quick checks
    uv run --project api --env-file api/.env python evals/run.py --case case-07
"""

import argparse
import json
import sys
from pathlib import Path

# Works because `uv run --project api` runs inside the api's virtualenv, where the notedraft package is installed.
from notedraft.draft import draft_note

# Paths are relative to this file, so the script works from any folder.
ROOT = Path(__file__).parent
CASES_DIR = ROOT / "cases"
RESULTS_DIR = ROOT / "results"


# ---------- Rule checks ----------


def check_case(case: dict, result: dict) -> dict:
    """Returns {check: {"pass": bool, "detail": str}} for every check that applies to this case."""
    expect = case["expect"]  # the answer key
    note = result["masked_note"]  # score the masked note: the same text the database stores
    # The whole note as one string, so "is 8/10 anywhere in it?" is a single `in` check.
    # ensure_ascii=False keeps characters like "×" readable instead of turning them into ×.
    note_text = json.dumps(note, ensure_ascii=False)
    checks: dict[str, dict] = {}

    # 1. All four SOAP sections filled in. .strip() so a section that's only spaces counts as empty.
    empty = [k for k, v in note["soap"].items() if not v.strip()]
    checks["soap_sections"] = {"pass": not empty, "detail": f"empty: {empty}" if empty else ""}

    # 2. Every expected number copied exactly. "8/10" must appear as "8/10"; "80%" alone doesn't count.
    missing = [n for n in expect.get("numbers", []) if n not in note_text]
    checks["numbers"] = {"pass": not missing, "detail": f"missing: {missing}" if missing else ""}

    # 3. Billing code and units. Compared as a pair so one check covers both.
    got = (note["billing"]["code"], note["billing"]["units"])
    # A case with no session length leaves "units" out: then compare got[1] with itself, so only the code is checked.
    want = (expect["code"], expect.get("units", got[1]))
    checks["billing"] = {"pass": got == want, "detail": "" if got == want else f"got {got}, want {want}"}

    # 4. No PHI sent to the model: none of these strings may be in the text Claude received.
    # .lower() on both sides so "JAMIE" or "jamie" leaking would still be caught.
    leaked = [s for s in expect.get("must_not_contain", []) if s.lower() in result["masked_input"].lower()]
    checks["no_phi"] = {"pass": not leaked, "detail": f"sent to model: {leaked}" if leaked else ""}

    return checks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true", help="first 5 cases only")
    parser.add_argument("--case", help="run one case by id, e.g. case-07")
    args = parser.parse_args()

    # sorted() so case-01 runs before case-02 every time (glob order isn't guaranteed).
    cases = [json.loads(p.read_text()) for p in sorted(CASES_DIR.glob("case-*.json"))]
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
    elif args.fast:
        cases = cases[:5]
    if not cases:
        print("no cases found")
        return 1

    # Step 3: call the real model on each case and print what comes back. Costs 1 API call per case.
    for case in cases:
        print(f"=== {case['id']}: {case['note']}")
        # Same function the API uses. .get() because client_name and minutes are optional in a case.
        result = draft_note(case["input"], case.get("client_name", ""), case.get("minutes"))
        # What Claude was sent: the name should be [CLIENT] here.
        print("masked_input:", result["masked_input"])
        # What Claude returned, still masked. indent=2 prints the JSON readably.
        print(json.dumps(result["masked_note"], indent=2))
        # Step 4: score it against the answer key.
        print("checks:", json.dumps(check_case(case, result), indent=2))
    return 0


if __name__ == "__main__":
    # The return value of main() becomes the exit code: 0 = success, 1 = failure (CI uses this in step 9).
    sys.exit(main())
