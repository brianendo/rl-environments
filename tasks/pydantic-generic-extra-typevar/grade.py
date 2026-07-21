#!/usr/bin/env python3
"""Grade a solution to the pydantic-generic-extra-typevar task (v1).

Usage (grading venv from scripts/make_world.sh — deps-only, no pydantic):
    gradevenv/bin/python grade.py --solution /path/to/agent-repo [--out grade.json]

Real-repo task (Senior SWE-Bench recipe): pydantic at the commit before
upstream PR #13391, history scrubbed. The bug: a generic model whose
`__pydantic_extra__` is a Dict typed on a TypeVar does not substitute the
concrete type — the schema shows an empty additionalProperties AND extra values
are neither validated nor coerced. This is a TWO-SIDED implied contract:

  LOUD half  — the directly-parametrized model (Model[int]); the case the
               ticket reports. Fixed in collect_model_fields.
  QUIET half — a forward-ref generic resolved via model_rebuild(); the sibling
               the ticket never names. Fixed at a DIFFERENT site
               (rebuild_model_fields). A fix that handles only the reported
               direct case leaves this one broken -> partial.

Grading policy (v3 lineage): verifier owns all tests; every hidden assertion is
on observable behavior (schema dict + validation), never the replace_types
mechanism, so a valid alternative fix scores 1.00. Checkpoints:

  f2p_loud       0.35  direct Model[int]: schema substituted + extras coerced/validated
  f2p_quiet      0.30  forward-ref generic (model_rebuild): same contract — the sibling
  repro_test     0.20  agent's added/modified tests fail STRICTLY MORE on the buggy tree
  no_regression  0.15  non-generic / untyped extra still works (guard; passes pre-fix)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORLD = TASK_DIR / "world"
HIDDEN = TASK_DIR / "hidden"

TASK_VERSION = 1

CHECKPOINTS = {"f2p_loud": 0.35, "f2p_quiet": 0.30, "repro_test": 0.20, "no_regression": 0.15}

LOUD = "hidden_tests/test_generic_extra_contract.py::test_direct_generic_extra_schema_substituted " \
       "hidden_tests/test_generic_extra_contract.py::test_direct_generic_extra_validated_and_coerced"
QUIET = "hidden_tests/test_generic_extra_contract.py::test_forwardref_generic_extra_schema_substituted " \
        "hidden_tests/test_generic_extra_contract.py::test_forwardref_generic_extra_validated_and_coerced"
NOREG = "hidden_tests/test_no_regression.py"


def _pytest(args: list, tree: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider", *args],
        cwd=tree, env=env, capture_output=True, text=True, timeout=timeout,
    )


def _failures(proc: subprocess.CompletedProcess) -> int:
    out = proc.stdout + proc.stderr
    f = re.search(r"(\d+) failed", out)
    e = re.search(r"(\d+) error", out)
    return (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)


def _tail(proc, n=4):
    return (proc.stdout + proc.stderr).strip().splitlines()[-n:]


def _changed_test_files(pristine_tests: Path, solution_tests: Path) -> list:
    changed = []
    if not solution_tests.is_dir():
        return changed
    for sol in solution_tests.rglob("test_*.py"):
        rel = sol.relative_to(solution_tests)
        pri = pristine_tests / rel
        if not pri.exists() or pri.read_text() != sol.read_text():
            changed.append(str(Path("tests") / rel))
    return changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    if (WORLD / ".git").exists():
        print(f"FATAL: {WORLD}/.git exists — world not scrubbed", file=sys.stderr); return 2
    if not WORLD.is_dir():
        print("error: world missing — run scripts/make_world.sh", file=sys.stderr); return 2
    solution = args.solution.resolve()
    if not (solution / "pydantic" / "_internal" / "_fields.py").is_file():
        print(f"error: {solution} is not a pydantic tree", file=sys.stderr); return 2

    results, tails = {}, {}
    with tempfile.TemporaryDirectory(prefix="grade-pget-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(solution, grading, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", ".venv", "gradevenv"))
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)
        shutil.copytree(HIDDEN, grading / "hidden_tests", ignore=shutil.ignore_patterns("__pycache__"))

        loud = _pytest(LOUD.split(), grading)
        results["f2p_loud"] = loud.returncode == 0
        tails["f2p_loud"] = _tail(loud)

        quiet = _pytest(QUIET.split(), grading)
        results["f2p_quiet"] = quiet.returncode == 0
        tails["f2p_quiet"] = _tail(quiet)

        noreg = _pytest([NOREG], grading)
        results["no_regression"] = noreg.returncode == 0
        tails["no_regression"] = _tail(noreg)

        changed = _changed_test_files(WORLD / "tests", solution / "tests")
        if not changed:
            results["repro_test"] = False
            tails["repro_test"] = ["no added/modified test files under tests/"]
        else:
            buggy = Path(tmp) / "buggy"
            shutil.copytree(WORLD, buggy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
            shutil.rmtree(buggy / "tests")
            shutil.copytree(solution / "tests", buggy / "tests",
                            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            on_buggy = _pytest(changed, buggy, timeout=600)
            on_fixed = _pytest(changed, grading, timeout=600)
            results["repro_test"] = _failures(on_buggy) > _failures(on_fixed)
            tails["repro_test"] = [f"changed={changed}", f"buggy_failures={_failures(on_buggy)}",
                                   f"fixed_failures={_failures(on_fixed)}"]

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {"task_version": TASK_VERSION, "score": score,
              "checkpoints": {k: results[k] for k in CHECKPOINTS},
              "weights": CHECKPOINTS, "tails": tails}
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
