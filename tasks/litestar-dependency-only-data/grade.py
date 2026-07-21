#!/usr/bin/env python3
"""Grade a solution to the litestar-dependency-only-data task (v1).

Usage (grading venv from scripts/make_world.sh — deps-only, no litestar):
    gradevenv/bin/python grade.py --solution /path/to/agent-repo [--out grade.json]

Real-repo task (Senior SWE-Bench recipe): litestar at the commit before upstream
PR #4833, history scrubbed. A TWO-SIDED implied-contract task whose two fix sites
are in DIFFERENT modules (the property that makes it gate, per the pandera-vs-
pydantic site-distance finding):

  LOUD  (litestar/_openapi/path_item.py) — the reported case: a `data` reserved
        kwarg declared only in a DEPENDENCY must show in the OpenAPI schema and be
        parsed/injected at runtime.
  QUIET (litestar/_kwargs/kwargs_model.py) — the unreported sibling in a different
        module: disagreeing `data` types across sources must surface as a config
        error. A fix that only handles the reported dependency-only case (in
        _openapi) leaves this broken.

Verified: applying ONLY the _openapi fix passes the loud facet but leaves the
quiet facet failing. Grading is contract-coupled (observable schema/HTTP/raise),
never the oracle mechanism. Checkpoints:

  f2p_loud       0.35  dependency-only data: schema + runtime injection
  f2p_quiet      0.30  cross-source data-type mismatch is a config error
  repro_test     0.20  agent's added/modified tests fail STRICTLY MORE on buggy tree
  no_regression  0.15  direct handler data + agreeing types still work (passes pre-fix)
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

C = "hidden_tests/test_dependency_data_contract.py"
LOUD = [f"{C}::test_dependency_only_data_in_openapi_schema",
        f"{C}::test_dependency_only_data_parsed_and_injected_at_runtime"]
QUIET = [f"{C}::test_data_type_mismatch_handler_vs_dependency_is_a_config_error",
         f"{C}::test_data_type_mismatch_between_dependencies_is_a_config_error"]
NOREG = ["hidden_tests/test_no_regression.py"]

# litestar's pyproject sets filterwarnings referencing plugins the gradevenv
# lacks (trio) and asyncio config keys; clear them.
PYTEST_BASE = ["-q", "-o", "filterwarnings=", "-o", "addopts=", "-p", "no:cacheprovider"]


def _pytest(args: list, tree: Path, timeout: int = 300, noconftest: bool = False):
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-m", "pytest", *PYTEST_BASE]
    if noconftest:
        cmd.append("--noconftest")
    return subprocess.run(cmd + args, cwd=tree, env=env, capture_output=True, text=True, timeout=timeout)


def _failures(proc):
    out = proc.stdout + proc.stderr
    f = re.search(r"(\d+) failed", out)
    e = re.search(r"(\d+) error", out)
    return (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)


def _tail(proc, n=4):
    return (proc.stdout + proc.stderr).strip().splitlines()[-n:]


def _changed_test_files(pristine_tests: Path, solution_tests: Path):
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
        print(f"FATAL: {WORLD}/.git exists — not scrubbed", file=sys.stderr); return 2
    if not WORLD.is_dir():
        print("error: world missing — run scripts/make_world.sh", file=sys.stderr); return 2
    solution = args.solution.resolve()
    if not (solution / "litestar" / "_openapi" / "path_item.py").is_file():
        print(f"error: {solution} is not a litestar tree", file=sys.stderr); return 2

    results, tails = {}, {}
    with tempfile.TemporaryDirectory(prefix="grade-litd-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(solution, grading, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", ".venv", "gradevenv"))
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)
        shutil.copytree(HIDDEN, grading / "hidden_tests", ignore=shutil.ignore_patterns("__pycache__"))

        # hidden contract tests are self-contained → --noconftest (avoids the
        # repo's heavy test-infra conftest: redis, pytest-lazy-fixtures, polyfactory)
        loud = _pytest(LOUD, grading, noconftest=True)
        results["f2p_loud"] = loud.returncode == 0
        tails["f2p_loud"] = _tail(loud)

        quiet = _pytest(QUIET, grading, noconftest=True)
        results["f2p_quiet"] = quiet.returncode == 0
        tails["f2p_quiet"] = _tail(quiet)

        noreg = _pytest(NOREG, grading, noconftest=True)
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
            # --noconftest: litestar's tests/conftest.py imports a deep chain of
            # optional extras (redis, valkey, cryptography, ...); a regression
            # test for this bug is self-contained (builds Litestar([handler])),
            # and polyfactory is installed for tests that live in an existing
            # file importing tests.models.
            on_buggy = _pytest(changed, buggy, timeout=600, noconftest=True)
            on_fixed = _pytest(changed, grading, timeout=600, noconftest=True)
            results["repro_test"] = _failures(on_buggy) > _failures(on_fixed)
            tails["repro_test"] = [f"changed={changed}", f"buggy_failures={_failures(on_buggy)}",
                                   f"fixed_failures={_failures(on_fixed)}"]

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
