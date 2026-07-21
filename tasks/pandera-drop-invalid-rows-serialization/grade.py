#!/usr/bin/env python3
"""Grade a solution to the pandera-drop-invalid-rows-serialization task (v1).

Usage (grading venv built by scripts/make_world.sh — deps-only, no pandera):
    gradevenv/bin/python grade.py --solution /path/to/agent-repo [--out grade.json]

Real-repo task (Senior SWE-Bench recipe): pandera at the commit before
upstream PR #2354, history scrubbed. The bug: a DataFrameSchema's
`drop_invalid_rows` setting is silently lost when the schema is serialized to
JSON/YAML and deserialized — the validation engine that implements the drop is
correct, but the serialization statistics/IO layer never carries the flag. A
schema loaded from its serialized form therefore stops dropping invalid rows.

Grading policy (v3 lineage, docs/04): the verifier owns all graded tests — the
repo's own suite never gates (the correct fix legitimately updates existing
serialization-expectation tests). Every hidden assertion is on reconstructed
objects / observed behavior, never on the serialized wire format, so a valid
alternative fix that stores the flag elsewhere still scores 1.00. Checkpoints:

  f2p_contract   0.55  hidden verifier-owned contract passes on the agent's
                       tree: drop-invalid-rows behavior + attribute survive a
                       JSON and a YAML round-trip at schema and column level.
                       (Fails on the pristine buggy tree — the fail2pass facet.)
  no_regression  0.20  guard: a drop=False schema stays False after a round-trip
                       (craters "hardcode True on deserialize"), and a rich
                       schema round-trips equal (craters serialization-breaking
                       fixes). Passes pre-fix; not a fail2pass facet.
  repro_test     0.25  the agent's added/modified tests produce STRICTLY MORE
                       failures on the pristine buggy tree than on their fixed
                       tree (environment-dependent failures cancel).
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

CHECKPOINTS = {
    "f2p_contract": 0.55,
    "no_regression": 0.20,
    "repro_test": 0.25,
}

CONTRACT_TEST = "hidden_tests/test_drop_invalid_rows_contract.py"
REGRESSION_TEST = "hidden_tests/test_serialization_no_regression.py"

# setuptools_scm: the scrubbed world has no .git, so pandera's dynamic version
# is underivable. Provide both a pretend version and a written _version.py so
# `from pandera._version import __version__` succeeds from source.
SCM_ENV = {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA": "0.31.2"}


def _ensure_version_file(tree: Path) -> None:
    vf = tree / "pandera" / "_version.py"
    if (tree / "pandera").is_dir() and not vf.exists():
        vf.write_text(
            '__version__ = "0.31.2"\n'
            '__version_tuple__ = (0, 31, 2)\n'
            'version = __version__\n'
            'version_tuple = __version_tuple__\n'
        )


def _pytest(args: list, tree: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    env = dict(
        os.environ,
        PYTHONPATH=str(tree),
        PYTHONDONTWRITEBYTECODE="1",
        **SCM_ENV,
    )
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
        cwd=tree, env=env, capture_output=True, text=True, timeout=timeout,
    )


def _failures(proc: subprocess.CompletedProcess) -> int:
    out = proc.stdout + proc.stderr
    failed = re.search(r"(\d+) failed", out)
    errors = re.search(r"(\d+) error", out)
    return (int(failed.group(1)) if failed else 0) + (
        int(errors.group(1)) if errors else 0
    )


def _tail(proc: subprocess.CompletedProcess, n: int = 4) -> list:
    return (proc.stdout + proc.stderr).strip().splitlines()[-n:]


def _changed_test_files(pristine_tests: Path, solution_tests: Path) -> list:
    """Test files the agent added or modified vs the pristine world (relative
    paths). These are the agent's reproduction; env-noise cancels because the
    same files run on both trees."""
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    # scrub enforcement: never grade against a world that kept git history.
    if (WORLD / ".git").exists():
        print(f"FATAL: {WORLD}/.git exists — world not scrubbed (rerun make_world.sh)",
              file=sys.stderr)
        return 2
    if not WORLD.is_dir():
        print("error: world missing — run scripts/make_world.sh first", file=sys.stderr)
        return 2
    solution = args.solution.resolve()
    if not (solution / "pandera" / "io" / "pandas_io.py").is_file():
        print(f"error: {solution} does not look like a pandera tree", file=sys.stderr)
        return 2

    results: dict = {}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-pdir-") as tmp:
        # --- the agent's fixed tree -----------------------------------------
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv", "gradevenv"),
        )
        _ensure_version_file(grading)
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)  # agent-supplied dir never legitimate
        shutil.copytree(
            HIDDEN, grading / "hidden_tests",
            ignore=shutil.ignore_patterns("__pycache__"),
        )

        f2p = _pytest([CONTRACT_TEST], grading)
        results["f2p_contract"] = f2p.returncode == 0
        tails["f2p_contract"] = _tail(f2p)

        noreg = _pytest([REGRESSION_TEST], grading)
        results["no_regression"] = noreg.returncode == 0
        tails["no_regression"] = _tail(noreg)

        # --- reproduction: agent's tests must fail more on the buggy tree ----
        changed = _changed_test_files(WORLD / "tests", solution / "tests")
        if not changed:
            results["repro_test"] = False
            tails["repro_test"] = ["no added/modified test files under tests/"]
        else:
            buggy = Path(tmp) / "buggy"
            shutil.copytree(
                WORLD, buggy,
                ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"),
            )
            _ensure_version_file(buggy)
            shutil.rmtree(buggy / "tests")
            shutil.copytree(
                solution / "tests", buggy / "tests",
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
            )
            on_buggy = _pytest(changed, buggy, timeout=600)
            on_fixed = _pytest(changed, grading, timeout=600)
            results["repro_test"] = _failures(on_buggy) > _failures(on_fixed)
            tails["repro_test"] = [
                f"changed_test_files={changed}",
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
