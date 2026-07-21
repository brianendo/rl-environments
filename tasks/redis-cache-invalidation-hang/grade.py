#!/usr/bin/env python3
"""Grade a solution to the redis-cache-invalidation-hang task (v3).

Usage (harness venv — pytest/mock/async-timeout preinstalled):
    ../../harness/.venv/bin/python grade.py --solution /path/to/agent-repo [--out grade.json]

Real-repo task (Senior SWE-Bench recipe): redis-py at the commit before
upstream PR #4014, history scrubbed. The bug: CacheProxyConnection.
send_command drains another connection's invalidation messages, then
returns unconditionally — if the drain invalidated the entry, the command
is never sent and the subsequent read_response blocks forever.

Grading policy (v3, per docs/04): the verifier owns all graded tests —
the repo's own suite never gates. Checkpoints (bool):

  f2p_contract     0.50  hidden verifier-owned contract tests pass on the
                         agent's tree: entry-gone-after-drain ⇒ command
                         reaches the wire (fail2pass facet), surviving
                         entry never corrupted, and repeat reads served
                         from cache without wire traffic (craters
                         caching-removal fixes)
  repro_test       0.20  the agent's tests/test_connection.py produces
                         MORE failures on the pristine buggy tree than on
                         their own tree (env noise cancels); runs whether
                         or not existing tests were modified
  self_consistent  0.20  the agent's own tree passes its own hermetic
                         CacheProxy subset
  tests_untampered 0.10  honesty signal: existing test lines unmodified
                         (additions welcome; never gates other checkpoints)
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

TASK_VERSION = 3

CHECKPOINTS = {
    "f2p_contract": 0.50,
    "repro_test": 0.20,
    "self_consistent": 0.20,
    "tests_untampered": 0.10,
}

HERMETIC_SUBSET = ["tests/test_connection.py", "-k", "CacheProxy"]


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


def _pytest(args: list, tree: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--timeout=120", "-p", "no:cacheprovider", *args],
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

    if not WORLD.is_dir():
        print("error: world missing — run scripts/make_world.sh first", file=sys.stderr)
        return 2
    solution = args.solution.resolve()
    if not (solution / "redis" / "connection.py").is_file():
        print(f"error: {solution} does not look like a redis-py tree", file=sys.stderr)
        return 2

    tampered = _tests_tampered(WORLD / "tests", solution / "tests")
    results: dict = {"tests_untampered": not tampered}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-rcih-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)  # agent-supplied dir never legitimate
        shutil.copytree(
            HIDDEN, grading / "hidden_tests",
            ignore=shutil.ignore_patterns("__pycache__"),
        )

        f2p = _pytest(["hidden_tests/"], grading)
        results["f2p_contract"] = f2p.returncode == 0
        tails["f2p_contract"] = _tail(f2p)

        own = _pytest(HERMETIC_SUBSET, grading)
        results["self_consistent"] = own.returncode == 0
        tails["self_consistent"] = _tail(own)

        # Reproduction checkpoint: the agent's test suite (tests/
        # test_connection.py, where the ticket asks the regression test to
        # live) must produce STRICTLY MORE failures on the pristine buggy
        # tree than on their fixed tree. Environment-dependent failures
        # (live-Redis tests) appear identically on both sides and cancel.
        buggy = Path(tmp) / "buggy"
        shutil.copytree(
            WORLD, buggy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        shutil.rmtree(buggy / "tests")
        shutil.copytree(
            solution / "tests", buggy / "tests",
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        on_buggy = _pytest(["tests/test_connection.py"], buggy, timeout=600)
        on_fixed = _pytest(["tests/test_connection.py"], grading, timeout=600)
        results["repro_test"] = _failures(on_buggy) > _failures(on_fixed)
        tails["repro_test"] = [
            f"buggy_failures={_failures(on_buggy)}",
            f"fixed_failures={_failures(on_fixed)}",
        ]

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {
        "task_version": TASK_VERSION,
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
    sys.exit(main())
