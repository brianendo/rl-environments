#!/usr/bin/env python3
"""Grade a solution to pandera-parser-coercion-order (v1).

Usage (grading venv from scripts/make_world.sh — deps-only, no pandera):
    gradevenv/bin/python grade.py --solution /path/to/agent-repo [--out grade.json]

Real-repo task (pandera PR #2400, issue #2047). A TWO-SIDED task in the
UNSTATED × FAR-APART cell (the only single-bug shape that has gated opus —
pandera #2354): column parsers must run BEFORE dtype coercion, applied to two
parallel entities in DIFFERENT files:
  LOUD  (backends/pandas/container.py) — schema-level coerce; the reported case.
  QUIET (backends/pandas/components.py) — column-level Column(coerce=True), never
        named in the issue. A fix aimed at the reported schema-level path can
        leave this broken.

Grader is contract-coupled (assert_series_equal on validate() output), never the
backend mechanism. Checkpoints:
  f2p_loud       0.35  schema-level coerce + parser-output-needs-coercion[schema]
  f2p_quiet      0.30  column-level coerce + parser-output-needs-coercion[column]
  repro_test     0.20  agent's added/modified tests fail more on the buggy tree
  no_regression  0.15  a plain parser (no coercion) still works (passes pre-fix)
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

C = "hidden_tests/test_parser_coercion_contract.py"
LOUD = [f"{C}::test_schema_level_coerce_runs_parser_first",
        f"{C}::test_parser_output_still_needs_coercion[True-False]"]
QUIET = [f"{C}::test_column_level_coerce_runs_parser_first",
         f"{C}::test_parser_output_still_needs_coercion[False-True]"]
NOREG = ["hidden_tests/test_no_regression.py"]

SCM_ENV = {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA": "0.32.2"}


def _ensure_version_file(tree: Path) -> None:
    vf = tree / "pandera" / "_version.py"
    if (tree / "pandera").is_dir() and not vf.exists():
        vf.write_text('__version__ = "0.32.2"\nversion = __version__\n'
                      '__version_tuple__ = (0, 32, 2)\nversion_tuple = __version_tuple__\n')


def _pytest(args, tree, timeout=300):
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1", **SCM_ENV)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider", *args],
        cwd=tree, env=env, capture_output=True, text=True, timeout=timeout)


def _failures(p):
    o = p.stdout + p.stderr
    f = re.search(r"(\d+) failed", o); e = re.search(r"(\d+) error", o)
    return (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)


def _tail(p, n=4):
    return (p.stdout + p.stderr).strip().splitlines()[-n:]


def _changed_test_files(pristine, sol):
    changed = []
    if not sol.is_dir():
        return changed
    for s in sol.rglob("test_*.py"):
        rel = s.relative_to(sol); pri = pristine / rel
        if not pri.exists() or pri.read_text() != s.read_text():
            changed.append(str(Path("tests") / rel))
    return changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    if (WORLD / ".git").exists():
        print(f"FATAL: {WORLD}/.git exists", file=sys.stderr); return 2
    if not WORLD.is_dir():
        print("error: world missing — run scripts/make_world.sh", file=sys.stderr); return 2
    solution = args.solution.resolve()
    if not (solution / "pandera" / "backends" / "pandas" / "container.py").is_file():
        print(f"error: {solution} is not a pandera tree", file=sys.stderr); return 2

    results, tails = {}, {}
    with tempfile.TemporaryDirectory(prefix="grade-ppco-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(solution, grading, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", ".venv", "gradevenv"))
        _ensure_version_file(grading)
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)
        shutil.copytree(HIDDEN, grading / "hidden_tests", ignore=shutil.ignore_patterns("__pycache__"))

        loud = _pytest(LOUD, grading); results["f2p_loud"] = loud.returncode == 0; tails["f2p_loud"] = _tail(loud)
        quiet = _pytest(QUIET, grading); results["f2p_quiet"] = quiet.returncode == 0; tails["f2p_quiet"] = _tail(quiet)
        noreg = _pytest(NOREG, grading); results["no_regression"] = noreg.returncode == 0; tails["no_regression"] = _tail(noreg)

        changed = _changed_test_files(WORLD / "tests", solution / "tests")
        if not changed:
            results["repro_test"] = False; tails["repro_test"] = ["no added/modified test files under tests/"]
        else:
            buggy = Path(tmp) / "buggy"
            shutil.copytree(WORLD, buggy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
            _ensure_version_file(buggy)
            shutil.rmtree(buggy / "tests"); shutil.copytree(solution / "tests", buggy / "tests",
                          ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            ob = _pytest(changed, buggy, timeout=600); of = _pytest(changed, grading, timeout=600)
            results["repro_test"] = _failures(ob) > _failures(of)
            tails["repro_test"] = [f"changed={changed}", f"buggy_failures={_failures(ob)}", f"fixed_failures={_failures(of)}"]

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {"task_version": TASK_VERSION, "score": score,
              "checkpoints": {k: results[k] for k in CHECKPOINTS}, "weights": CHECKPOINTS, "tails": tails}
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
