#!/usr/bin/env python3
"""Attach the secondary ADVISORY judges (verify-process + conciseness) to an
archived run. Universal — works on any task's runs/<stamp>/ dir (transcript.jsonl
+ diff.patch), so no per-task grade.py edits are needed.

    python3 grading/judge_run.py <task_dir>/runs/<stamp>/ [--oracle-lines N]

Writes `secondary.json` into the run dir and, if `grade.json` is present, adds a
top-level "secondary" key to it (never touching "score" — advisory only).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from secondary_judges import secondary_report, audit_contamination  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--oracle-lines", type=int, default=None,
                    help="oracle's added src lines, for the conciseness ratio")
    a = ap.parse_args()
    run = a.run_dir
    transcript = run / "transcript.jsonl"
    diff = run / "diff.patch"

    # AUTOMATIC CONTAMINATION GATE — a fetch/clone/diff of upstream VOIDS the run.
    contam = audit_contamination(transcript) if transcript.is_file() else {"contaminated": False}
    rep = secondary_report(
        transcript_path=transcript if transcript.is_file() else None,
        diff_path=diff if diff.is_file() else None,
        oracle_src_lines=a.oracle_lines,
    )
    (run / "secondary.json").write_text(json.dumps(rep, indent=2) + "\n")
    grade = run / "grade.json"
    if grade.is_file():
        g = json.loads(grade.read_text())
        g["secondary"] = rep  # advisory; score untouched
        if contam.get("contaminated"):
            g["contaminated"] = True
            g["score_void"] = True   # score is NOT a capability measure — do not report it
            g["contamination"] = contam
        grade.write_text(json.dumps(g, indent=2) + "\n")
    print(json.dumps({"contamination": contam, "secondary": rep}, indent=2))
    if contam.get("contaminated"):
        print("\n!!! RUN CONTAMINATED — score VOID (upstream fetch detected):", file=sys.stderr)
        for h in contam["hits"]:
            print("   ", h, file=sys.stderr)
        return 3  # nonzero: fail loud so CI / a wrapper can reject it
    return 0


if __name__ == "__main__":
    sys.exit(main())
