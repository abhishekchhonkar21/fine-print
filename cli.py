"""Check an answer from the command line.

    python3 cli.py policy.txt answer.txt [--json]
    python3 cli.py --demo

Exit code: 0 everything supported, 1 something to fix, 2 could not run.
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from cases import CASES, POLICY
from checker import check


def show(result):
    print(f"{result.title} {result.detail}\n")
    for claim in result.claims:
        print(f"[{claim.verdict}] {claim.text}")
        for note in claim.notes:
            print(f"    {note.message}")
        if claim.line:
            print(f"    Policy: {claim.line.text}")
        print()


def as_json(result):
    """The useful parts only; word lists and other workings are left out."""
    claims = []
    for claim in result.claims:
        data = asdict(claim)
        data["line"] = claim.line.text if claim.line else None
        data["notes"] = [n.message for n in claim.notes]
        claims.append(data)
    return json.dumps({"ok": result.ok, "counts": result.counts, "claims": claims},
                      indent=2, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description="Check an AI answer against a policy, claim by claim.")
    parser.add_argument("policy", nargs="?", help="text file with the policy")
    parser.add_argument("answer", nargs="?", help="text file with the AI's answer")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--demo", action="store_true", help="run the four examples")
    args = parser.parse_args()

    if args.demo:
        for case in CASES.values():
            print(f"=== {case['label']} ===")
            show(check(POLICY, case["answer"]))
        return 0
    if not args.answer:
        parser.error("give a policy file and an answer file, or --demo")
    try:
        result = check(Path(args.policy).read_text("utf-8"), Path(args.answer).read_text("utf-8"))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    if args.json:
        print(as_json(result))
    else:
        show(result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
