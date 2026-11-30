"""Run the eval cases through draft_note, score each check, print a table and write results/latest.json.

    uv run --project api --env-file api/.env python evals/run.py          # all cases
    uv run --project api --env-file api/.env python evals/run.py --fast   # first 5, for quick checks
    uv run --project api --env-file api/.env python evals/run.py --case case-07

MODEL_PROVIDER=groq in api/.env (or in front of the command) runs everything on Groq instead; see notedraft/llm.py.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import anthropic
import groq
from pydantic import BaseModel

# Works because `uv run --project api` runs inside the api's virtualenv, where the notedraft package is installed.
# The judge goes through the same llm.complete() as the app, so with MODEL_PROVIDER=groq the whole run is Groq.
from notedraft import llm
from notedraft.draft import DraftError, draft_note

# Paths are relative to this file, so the script works from any folder.
ROOT = Path(__file__).parent
CASES_DIR = ROOT / "cases"
RESULTS_DIR = ROOT / "results"
THRESHOLD = 0.90  # a full run below this fails (CI in step 9)
# Every check, in report order. A case that errors fails all of these.
CHECKS = ["soap_sections", "numbers", "billing", "no_phi", "no_invented_facts", "facts_covered"]


# ---------- Claude as judge ----------


class Judgement(BaseModel):
    """The shape the judge must answer in. Lists, not a score: empty means pass, and each item says what's wrong."""

    unsupported_claims: list[str]  # claims in the note that the session notes don't support
    missing_facts: list[str]  # expected facts the note doesn't cover


JUDGE_PROMPT = """You check a clinical note written from a therapist's session notes.

1. unsupported_claims: list every claim in the note that the session notes do not support. Expanding shorthand \
("indep" -> "independently"), adding a percentage that matches a stated fraction, and writing "Not documented." \
are supported. Restating a fact in clinical language is supported. Anything that adds new trials, behaviours, \
prompts, causes, diagnoses or caregiver reports is unsupported.
2. missing_facts: from the list of expected facts, list the ones the note does not cover. Same meaning in different \
words counts as covered.

Ignore the billing section and the warnings: billing is calculated by code from the session length on the form, \
which you are not shown, and it is checked separately. Placeholders like [CLIENT] and [DATE_1] are fine. Return \
empty lists when there is nothing to report."""


def judge(masked_input: str, masked_note: dict, facts: list[str]) -> Judgement:
    # Only masked text goes to the model, the judge included (CLAUDE.md).
    content = (
        f"Session notes:\n{masked_input}\n\n"
        f"Clinical note (JSON):\n{json.dumps(masked_note, indent=2)}\n\n"
        "Expected facts:\n" + "\n".join(f"- {f}" for f in facts or ["(none)"])
    )
    # Same structured-output call as draft.py: the answer must match Judgement, and comes back as an object.
    # effort="low": a checklist, not hard reasoning, so cheaper and faster (Claude only; Groq ignores it).
    return llm.complete(JUDGE_PROMPT, content, Judgement, effort="low")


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

    # 5 and 6. Claude as judge: one call answers both questions.
    j = judge(result["masked_input"], note, expect.get("facts", []))
    # The judge's list items become the detail, so a failure says exactly which claim was invented.
    checks["no_invented_facts"] = {"pass": not j.unsupported_claims, "detail": "; ".join(j.unsupported_claims)}
    # Only scored when the case lists facts: a case with none (like the vague case-22) skips it.
    if expect.get("facts"):
        checks["facts_covered"] = {"pass": not j.missing_facts, "detail": "; ".join(j.missing_facts)}

    return checks


def run_case(case: dict) -> dict:
    """Draft one case and score it. Never raises: a failure is recorded, so one bad case can't stop the run."""
    start = time.perf_counter()  # a clock for measuring durations (more precise than time.time())
    try:
        result = draft_note(case["input"], case.get("client_name", ""), case.get("minutes"))
        checks = check_case(case, result)
        error = None
    # The errors we expect: the draft or the judge's answer was unusable (DraftError), or the API failed (bad key,
    # rate limit, outage) on either provider. Anything else is a bug in run.py and should crash.
    except (DraftError, anthropic.APIError, groq.APIError) as e:
        # A case that errors fails every check. If it were skipped instead, the score would go UP when things break.
        checks = {c: {"pass": False, "detail": "error"} for c in CHECKS}
        error = f"{type(e).__name__}: {e}"
    return {"id": case["id"], "checks": checks, "error": error, "seconds": round(time.perf_counter() - start, 1)}


# ---------- Report ----------


def summarise(results: list[dict]) -> dict:
    """Pass rate per check, plus one overall score."""
    per_check = {}
    for c in CHECKS:
        # Only cases where this check ran: facts_covered is skipped for cases with no facts, so it isn't counted.
        ran = [r["checks"][c]["pass"] for r in results if c in r["checks"]]
        # sum() of booleans counts the Trues (True == 1). A check that never ran counts as 100%, not a division by zero.
        per_check[c] = {"passed": sum(ran), "total": len(ran), "rate": sum(ran) / len(ran) if ran else 1.0}
    # Overall = every check run across every case, so a check that ran on more cases weighs more.
    passed = sum(v["passed"] for v in per_check.values())
    total = sum(v["total"] for v in per_check.values())
    return {"per_check": per_check, "overall": passed / total if total else 0.0}


def print_report(results: list[dict], summary: dict) -> None:
    # Format specs: <20 = left-align in 20 characters, >10 = right-align in 10, .0% = percentage with no decimals.
    print(f"\n{'check':<20}{'passed':>10}{'rate':>8}")
    for c, v in summary["per_check"].items():
        print(f"{c:<20}{v['passed']:>5}/{v['total']:<4}{v['rate']:>8.0%}")
    print(f"{'overall':<20}{'':>10}{summary['overall']:>8.0%}  (threshold {THRESHOLD:.0%})\n")

    # Then only what failed, with the reason: that's what you act on.
    for r in results:
        failed = {c: v["detail"] for c, v in r["checks"].items() if not v["pass"]}
        if r["error"]:
            print(f"  {r['id']}: ERROR {r['error']}")  # one line instead of six identical "error" lines
        elif failed:
            for c, detail in failed.items():
                print(f"  {r['id']} {c}: {detail}")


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

    model = llm.current_model()
    on_groq = llm.provider() == "groq"
    if on_groq:
        # Groq's free tier allows ~8K tokens a minute, about 2-3 calls. Wait out 429s (the SDK follows retry-after)
        # instead of recording them as failures. Set before the first call, when the client is created.
        os.environ.setdefault("GROQ_MAX_RETRIES", "10")
    print(f"running {len(cases)} cases with {model}...")
    # Run up to 5 cases at the same time. Each case spends almost all its time waiting for the model,
    # so threads overlap the waiting: 25 cases take about a fifth of the time. 5, not 25, to stay under rate limits.
    # On Groq, one at a time: parallel calls would only hit the per-minute limit sooner.
    # pool.map works like map(): results come back in the same order as `cases`, whichever case finishes first.
    with ThreadPoolExecutor(max_workers=1 if on_groq else 5) as pool:
        results = list(pool.map(run_case, cases))
    summary = summarise(results)
    print_report(results, summary)

    # Save everything: the score, per-check rates and every case's details. latest.json is committed (see
    # .gitignore), so a PR that changes the prompt also shows how the score changed.
    RESULTS_DIR.mkdir(exist_ok=True)  # git doesn't keep empty folders, so make sure it exists
    out = {
        "model": model,
        "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),  # e.g. 2026-11-27T14:05:09+00:00
        "cases": len(cases),
        **summary,  # unpacks per_check and overall into this dict
        "results": results,
    }
    # indent=2 so a git diff shows which lines changed; the final newline keeps editors and git happy.
    # Claude's results go to latest.json (committed, used by CI). Groq's go to latest-groq.json (gitignored), so a
    # development run on the free tier never overwrites the production model's record.
    name = "latest-groq.json" if on_groq else "latest.json"
    (RESULTS_DIR / name).write_text(json.dumps(out, indent=2) + "\n")
    print(f"saved evals/results/{name}")

    # Exit code: 1 fails CI (step 9). Only a full run can fail: 1 or 5 cases are too few to judge the prompt by.
    partial = args.fast or args.case
    return 0 if summary["overall"] >= THRESHOLD or partial else 1


if __name__ == "__main__":
    # The return value of main() becomes the exit code: 0 = success, 1 = failure (CI uses this in step 9).
    sys.exit(main())
