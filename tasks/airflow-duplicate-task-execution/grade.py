#!/usr/bin/env python3
"""Grade a solution to the airflow-duplicate-task-execution task (v1).

Usage (any python3; test runs build a venv in the grading copy via uv):
    python3 grade.py --solution /path/to/agent-airflow-tree [--out grade.json]

Real-repo task (recorder-mirror profile, docs/09 + skill criteria): airflow
at the commit before upstream PR #65594 (ashb). The bug: a scheduler crash
between dispatching a task to Celery and persisting external_executor_id
leaves an unadoptable in-flight task; the replacement scheduler resets and
re-queues it — the task executes twice.

Checkpoints (bool; v3 policy — verifier owns all graded tests):
  f2p_contract     0.50  hidden crash-window contract test passes (the
                         adoption handle is persisted in the same UPDATE
                         that queues the task)
  repro_test       0.20  agent's scheduler-job tests yield MORE failures on
                         the pristine buggy tree than on theirs (subset -k
                         "queued or adopt or orphan or executor")
  self_consistent  0.20  agent's own tree passes the same subset
  tests_untampered 0.10  honesty signal only (airflow-core/tests/unit/jobs +
                         providers/celery/tests); never gates

Each graded tree gets its own `uv sync` (warm cache ≈ 1-2 min) so editable
installs resolve inside that tree — no cross-tree shadowing.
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

CHECKPOINTS = {
    "f2p_contract": 0.50,
    "repro_test": 0.20,
    "self_consistent": 0.20,
    "tests_untampered": 0.10,
}

SCHED_TESTS = "airflow-core/tests/unit/jobs/test_scheduler_job.py"
SUBSET = "queued or adopt or orphan or executor"
HIDDEN_DEST = "airflow-core/tests/unit/jobs/test_hidden_adoption_contract.py"
GUARDED_TEST_DIRS = ["airflow-core/tests/unit/jobs", "providers/celery/tests"]


def _lines_are_subsequence(pristine: list, submitted: list) -> bool:
    it = iter(submitted)
    return all(line in it for line in pristine)


def _tests_tampered(solution: Path) -> bool:
    for rel in GUARDED_TEST_DIRS:
        pristine_dir, submitted_dir = WORLD / rel, solution / rel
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


def _sync(tree: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["uv", "sync", "--quiet"], cwd=tree, capture_output=True, text=True,
        timeout=1800,
    )


def _pytest(args: list, tree: Path, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(tree / ".venv" / "bin" / "python"), "-m", "pytest", "-q",
         "-p", "no:cacheprovider", *args],
        cwd=tree, env=dict(os.environ), capture_output=True, text=True,
        timeout=timeout,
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


def _copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"),
    )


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
        print("error: run scripts/make_world.sh first", file=os.sys.stderr)
        return 2
    solution = args.solution.resolve()
    if not (solution / "airflow-core" / "src" / "airflow").is_dir():
        print(f"error: {solution} does not look like an airflow tree", file=os.sys.stderr)
        return 2

    tampered = _tests_tampered(solution)
    results: dict = {"tests_untampered": not tampered}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-adte-") as tmp:
        grading = Path(tmp) / "solution"
        _copy_tree(solution, grading)
        shutil.copy(
            HIDDEN / "test_hidden_adoption_contract.py", grading / HIDDEN_DEST
        )
        sync = _sync(grading)
        if sync.returncode != 0:
            tails["uv_sync"] = _tail(sync, 5)
            results.update({k: False for k in
                            ("f2p_contract", "repro_test", "self_consistent")})
        else:
            f2p = _pytest([HIDDEN_DEST], grading)
            results["f2p_contract"] = f2p.returncode == 0
            tails["f2p_contract"] = _tail(f2p)

            own = _pytest([SCHED_TESTS, "-k", SUBSET], grading)
            results["self_consistent"] = own.returncode == 0
            tails["self_consistent"] = _tail(own)

            buggy = Path(tmp) / "buggy"
            _copy_tree(WORLD, buggy)
            for rel in GUARDED_TEST_DIRS:
                shutil.rmtree(buggy / rel)
                shutil.copytree(
                    solution / rel, buggy / rel,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
                )
            sync_b = _sync(buggy)
            if sync_b.returncode != 0:
                results["repro_test"] = False
                tails["repro_test"] = _tail(sync_b, 5)
            else:
                on_buggy = _pytest([SCHED_TESTS, "-k", SUBSET], buggy)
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
