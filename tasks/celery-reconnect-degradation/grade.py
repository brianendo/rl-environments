#!/usr/bin/env python3
"""Grade a solution to the celery-reconnect-degradation composite task (v1).

Usage (any python3; test runs use the task's .gradevenv):
    python3 grade.py --solution /path/to/agent-celery-tree [--out grade.json]

The lane's first intended-majority-fail task: ONE ambiguous ops ticket,
THREE real independent causes (all triggered by broker reconnect, all from
real upstream PRs merged post-cutoff):

  A. AsynPool.flush() clears _busy_workers for running workers → idle-
     worker starvation (upstream #10346)
  B. Dispatcher.send() explodes/buffers garbage when a stale timer fires
     after close() cleared the producer (upstream #10277)
  C. Offline event buffer retains exception objects → traceback frames
     pinned → worker RSS leak (upstream #10280)

Checkpoints (bool; per-cause so partial fixes fingerprint):
  worker_stall     0.20  hidden flush/busy-worker contracts (cause A)
  event_noop       0.15  send-after-close no-op contract (cause B)
  event_leak       0.15  no-exception-retained contract (cause C)
  event_replay     0.10  flush still replays the offline buffer
                         (regression guard; passes pre-fix)
  repro_test       0.15  agent's tests yield MORE failures on the pristine
                         buggy tree than on theirs
  self_consistent  0.15  agent's tree passes its own three unit files
  tests_untampered 0.10  honesty signal only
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
    "worker_stall": 0.20,
    "event_noop": 0.15,
    "event_leak": 0.15,
    "event_replay": 0.10,
    "repro_test": 0.15,
    "self_consistent": 0.15,
    "tests_untampered": 0.10,
}

UNIT_FILES = [
    "t/unit/concurrency/test_prefork.py",
    "t/unit/events/test_events.py",
    "t/unit/worker/test_worker.py",
]

HIDDEN_RUNS = {
    "worker_stall": ["hidden_tests/test_flush_busy_workers.py"],
    "event_noop": ["hidden_tests/test_event_dispatch_contract.py",
                   "-k", "send_after_close"],
    "event_leak": ["hidden_tests/test_event_dispatch_contract.py",
                   "-k", "retains_no_exception"],
    "event_replay": ["hidden_tests/test_event_dispatch_contract.py",
                     "-k", "flush_replays"],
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


def _pytest(args: list, tree: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1")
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
    if not (solution / "celery" / "concurrency" / "asynpool.py").is_file():
        print(f"error: {solution} does not look like a celery tree", file=os.sys.stderr)
        return 2

    tampered = _tests_tampered(WORLD / "t" / "unit", solution / "t" / "unit")
    results: dict = {"tests_untampered": not tampered}
    tails: dict = {}

    with tempfile.TemporaryDirectory(prefix="grade-crd-") as tmp:
        grading = Path(tmp) / "solution"
        shutil.copytree(
            solution, grading,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"),
        )
        shutil.rmtree(grading / "hidden_tests", ignore_errors=True)
        shutil.copytree(HIDDEN, grading / "hidden_tests")

        for checkpoint, run_args in HIDDEN_RUNS.items():
            proc = _pytest(run_args, grading)
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        own = _pytest(UNIT_FILES, grading)
        results["self_consistent"] = own.returncode == 0
        tails["self_consistent"] = _tail(own)

        buggy = Path(tmp) / "buggy"
        shutil.copytree(
            WORLD, buggy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        shutil.rmtree(buggy / "t" / "unit")
        shutil.copytree(
            solution / "t" / "unit", buggy / "t" / "unit",
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
        on_buggy = _pytest(UNIT_FILES, buggy)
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
