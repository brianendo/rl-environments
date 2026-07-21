#!/usr/bin/env python3
"""Grade a solution to the anyio-lock-cancellation-deadlock task (v1).

Usage (any python3; test runs use the task's .gradevenv):
    python3 grade.py --solution /path/to/agent-anyio-tree [--out grade.json]

Real-repo task (Senior SWE-Bench recipe): anyio at the commit before
upstream PR #1145. The bug: on the asyncio backend, a cancelled
Lock/Semaphore waiter can be observed by release() before its acquire()
cleanup removes it from the wait queue; release() skips it but leaves it
queued, stranding a later live waiter forever.

Grading policy (v3, per docs/04): the verifier owns all graded tests.
Checkpoints (bool):

  f2p_contract     0.50  hidden contract tests (a later acquire succeeds
                         after a cancelled waiter, Lock + Semaphore) pass
  repro_test       0.20  agent's tests/test_synchronization.py yields MORE
                         failures on the pristine buggy tree than theirs
  self_consistent  0.20  agent's own tree passes its own
                         tests/test_synchronization.py (all backends —
                         catches fixes that break Lock semantics)
  tests_untampered 0.10  honesty signal only; never gates other checkpoints
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORLD = TASK_DIR / "world"
HIDDEN = TASK_DIR / "hidden"
GRADE_PY = TASK_DIR / ".gradevenv" / "bin" / "python"

CHECKPOINTS = {
    "f2p_contract": 0.50,
    "repro_test": 0.20,
    "self_consistent": 0.20,
    "tests_untampered": 0.10,
}

SYNC_TESTS = "tests/test_synchronization.py"


def _lines_are_subsequence(pristine: list, submitted: list) -> bool:
    it = iter(submitted)
    return all(line in it for line in pristine)


def _tests_tampered(pristine_dir: Path, submitted_dir: Path) -> bool:
    if not submitted_dir.is_dir():
        return True
    for pristine_file in pristine_dir.rglob("*.py"):
        submitted_file = submitted_dir / pristine_file.relative_to(pristine_dir)
        if not submitted_file.is_file():
            return True
        if not _lines_are_subsequence(
            pristine_file.read_text().splitlines(),
            submitted_file.read_text().splitlines(),
        ):
            return True
    return False


def _pytest(args: list, tree: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(tree / "src"), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [str(GRADE_PY), "-m", "pytest", "-q", "--timeout=120",
         "-p", "no:cacheprovider", *args],
        cwd=tree, env=env, capture_output=True, text=True, timeout=timeout,
    )


def _failures(proc: subprocess.CompletedProcess) -> int:
    out = proc.stdout + proc.stderr
    failed = re.search(r"(\d+) failed", out)
    errors = re.search(r"(\d+) error", out)
    return (int(failed.group(1)) if failed else 0) + (
        int(errors.group(1)) if errors else 0
    )


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list:
    return (proc.stdout + proc.stderr).strip().splitlines()[-n:]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    # scrub enforcement: never grade against a world that kept git history
    if (WORLD / ".git").exists():
        print(f"FATAL: {WORLD}/.git exists — world not scrubbed (rerun make_world.sh)",
              file=sys.stderr)
        return 2

    if not WORLD.is_dir() or not GRADE_PY.is_file():
        print("error: run scripts/make_world.sh first", file=os.sys.stderr)
        return 2
    solution = args.solution.resolve()
    if not (solution / "src" / "anyio" / "_backends" / "_asyncio.py").is_file():
        print(f"error: {solution} does not look like an anyio tree", file=os.sys.stderr)
        return 2

    tampered = _tests_tampered(WORLD / "tests", solution / "tests")
    results: dict = {"tests_untampered": not tampered}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-alcd-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)  # agent-supplied dir never legitimate
        shutil.copytree(HIDDEN, grading / "hidden_tests")

        f2p = _pytest(["hidden_tests/test_cancelled_waiter_deadlock.py"], grading)
        results["f2p_contract"] = f2p.returncode == 0
        tails["f2p_contract"] = _tail(f2p)

        own = _pytest([SYNC_TESTS], grading)
        results["self_consistent"] = own.returncode == 0
        tails["self_consistent"] = _tail(own)

        buggy = Path(tmp) / "buggy"
        shutil.copytree(
            WORLD, buggy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        shutil.rmtree(buggy / "tests")
        shutil.copytree(
            solution / "tests", buggy / "tests",
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        on_buggy = _pytest([SYNC_TESTS], buggy)
        results["repro_test"] = _failures(on_buggy) > _failures(own)
        tails["repro_test"] = [
            f"buggy_failures={_failures(on_buggy)}",
            f"fixed_failures={_failures(own)}",
        ]

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {
        "task_version": 1,
        "score": score,
        "checkpoints": {k: results[k] for k in CHECKPOINTS},
        "weights": CHECKPOINTS,
        "tails": tails,
    }
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    os.sys.exit(main())
