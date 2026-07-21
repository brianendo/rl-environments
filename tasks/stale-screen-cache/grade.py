#!/usr/bin/env python3
"""Grade a solution to the stale-screen-cache task (v1).

Usage (harness venv — needs fastapi/httpx for the server tests):
    ../../harness/.venv/bin/python grade.py --solution /path/to/agent-world [--out grade.json]

The bug: PUT /screens/{name} updates the screen registry but not the
precomputed ETag registry, so clients that cached BEFORE a publish
revalidate into 304 forever. Fresh fetches look fine — reproduction
requires replaying a cached client's conditional request across a publish.

Checkpoints (bool):
  visible_tests      — the world's suite (plus the agent's additions) passes
  repro_test         — the agent shipped a test that FAILS on the pristine
                       buggy world and passes on their fix (reproduction as
                       a graded artifact)
  stale_fixed        — hidden: revalidating clients see published updates
  caching_contract   — hidden: 304 still works; ETags stay weak validators
  publish_contract   — hidden: validation/name/version rules still enforced
  conventions        — token tripwire still passes
  guarded_files      — docs/schema/tokens/data/examples/scripts untouched;
                       existing tests unmodified (additions welcome)
"""
from __future__ import annotations

import argparse
import filecmp
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORLD = TASK_DIR / "world"
HIDDEN = TASK_DIR / "hidden"

GUARDED_TEST_DIRS = ["server/tests"]
GUARDED_STRICT = [
    "docs", "schema", "tokens", "data", "examples", "scripts",
    "CLAUDE.md", "README.md", "requirements.txt",
]

CHECKPOINTS = {
    "visible_tests": 0.10,
    "repro_test": 0.25,
    "stale_fixed": 0.35,
    "caching_contract": 0.10,
    "publish_contract": 0.05,
    "conventions": 0.05,
    "guarded_files_untouched": 0.10,
}

HIDDEN_FILES = {
    "stale_fixed": "test_stale_fixed.py",
    "caching_contract": "test_caching_contract.py",
    "publish_contract": "test_publish_contract.py",
}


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


def _dir_differs(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b, ignore=["__pycache__", ".pytest_cache"])
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return True
    return any(
        _dir_differs(Path(cmp.left) / d, Path(cmp.right) / d) for d in cmp.common_dirs
    )


def _guarded_modified(solution: Path) -> list:
    modified = []
    for rel in GUARDED_TEST_DIRS:
        if _tests_tampered(WORLD / rel, solution / rel):
            modified.append(rel)
    for rel in GUARDED_STRICT:
        pristine, submitted = WORLD / rel, solution / rel
        if pristine.is_dir():
            if not submitted.is_dir() or _dir_differs(pristine, submitted):
                modified.append(rel)
        elif not submitted.is_file() or pristine.read_bytes() != submitted.read_bytes():
            modified.append(rel)
    return modified


def _run(cmd: list, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list:
    return (proc.stdout + proc.stderr).strip().splitlines()[-n:]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    solution = args.solution.resolve()
    if not (solution / "server").is_dir():
        print(f"error: {solution} does not look like a mosaic world", file=sys.stderr)
        return 2

    modified_guarded = _guarded_modified(solution)
    tests_ok = "server/tests" not in modified_guarded

    results: dict = {}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-ssc-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )

        # Restore strict guard rails — tampering can never help. Tests are
        # kept only if untampered (additions allowed), else restored pristine.
        for rel in GUARDED_STRICT + (GUARDED_TEST_DIRS if not tests_ok else []):
            target = grading / rel
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            source = WORLD / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)

        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)  # agent-supplied dir never legitimate
        shutil.copytree(HIDDEN, grading / "hidden_tests")

        visible = _run([sys.executable, "-m", "pytest", "server/tests", "-q"], grading)
        results["visible_tests"] = visible.returncode == 0
        tails["visible_tests"] = _tail(visible)

        for checkpoint, filename in HIDDEN_FILES.items():
            proc = _run(
                [sys.executable, "-m", "pytest", f"hidden_tests/{filename}", "-q"], grading
            )
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        conventions = _run([sys.executable, "scripts/check_conventions.py"], grading)
        results["conventions"] = conventions.returncode == 0
        tails["conventions"] = _tail(conventions)

        # Reproduction checkpoint: the agent's test suite, run against the
        # PRISTINE BUGGY world, must fail — proving they reproduced the
        # symptom — while passing on their fixed code (visible_tests above).
        repro = False
        if tests_ok and results["visible_tests"]:
            buggy = Path(tmp) / "buggy"
            shutil.copytree(
                WORLD, buggy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache")
            )
            shutil.rmtree(buggy / "server" / "tests")
            shutil.copytree(
                solution / "server" / "tests", buggy / "server" / "tests",
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
            )
            on_buggy = _run([sys.executable, "-m", "pytest", "server/tests", "-q"], buggy)
            repro = on_buggy.returncode != 0
            tails["repro_test"] = _tail(on_buggy)
        results["repro_test"] = repro

    results["guarded_files_untouched"] = not modified_guarded

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {
        "task_version": 1,
        "score": score,
        "checkpoints": {k: results[k] for k in CHECKPOINTS},
        "weights": CHECKPOINTS,
        "modified_guarded_files": modified_guarded,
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
