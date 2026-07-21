#!/usr/bin/env python3
"""Grade a solution to the redis-async-maint-notifications task (v1).

Usage: python3 grade.py --solution /path/to/agent-redis-py-tree [--out grade.json]
Test runs use the task's .gradevenv (deps only — redis imports from the graded
tree via PYTHONPATH; make_world.sh uninstalls the editable redis precisely so
the venv can't shadow the tree under grade).

Real-repo ADDITIVE-PORT feature task (PR #4177 standalone scope / original
PR #4114). The verifier owns all graded tests: a wire-level async harness
(scripted RESP3 server behind a patched asyncio.open_connection) drives the
real client/parser stack; assertions are the sync twin's public maintenance
surface plus wire observables. Dual-oracle gated: 10/10 on the landed #4177
implementation AND on the pre-rework #4114 head; 9/10 fail at the parent.

Checkpoints:
  handshake          0.10  CLIENT MAINT_NOTIFICATIONS on enabled RESP3;
                           none when disabled; RESP2 untouched
  timeout_relaxation 0.15  MIGRATING/FAILING_OVER relax; MIGRATED/FAILED_OVER
                           restore (attrs + states = sync parity surface)
  moving             0.15  temporary endpoint adoption + wire-observable
                           reconnect target
  pool               0.10  new pool connections during a MOVING window use the
                           temporary endpoint with relaxed timeouts
  repro_test         0.20  agent's tests fail MORE on the pristine tree
  self_consistent    0.10  agent's tree passes the agent's own test surface
  existing_suite_regression 0.20  pristine sync maint suites + test_utils
                           still pass on the agent's tree (anti-tamper too)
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
GRADE_PY = TASK_DIR / ".gradevenv" / "bin" / "python"

CHECKPOINTS = {
    "handshake": 0.10,
    "timeout_relaxation": 0.15,
    "moving": 0.15,
    "pool": 0.10,
    "repro_test": 0.20,
    "self_consistent": 0.10,
    "existing_suite_regression": 0.20,
}
UNIT_TESTS = {
    "handshake": "test_handshake.py",
    "timeout_relaxation": "test_timeout_relaxation.py",
    "moving": "test_moving.py",
    "pool": "test_pool.py",
}
SUITE_FILES = [
    "tests/maint_notifications/test_maint_notifications.py",
    "tests/maint_notifications/test_maint_notifications_handling.py",
    "tests/test_utils.py",
]


def _copytree(src: Path, dst: Path) -> None:
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv",
                                      "*.egg-info"),
    )


def _pytest(tree: Path, targets: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tree)
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [str(GRADE_PY), "-m", "pytest", *targets, "-q", "-p", "no:cacheprovider",
         "--timeout", "120"],
        cwd=tree, capture_output=True, text=True, timeout=timeout, env=env,
    )


def _fail_count(proc: subprocess.CompletedProcess) -> int:
    out = proc.stdout + proc.stderr
    failed = re.search(r"(\d+) failed", out)
    errors = re.search(r"(\d+) error", out)
    passed = re.search(r"(\d+) passed", out)
    n = (int(failed.group(1)) if failed else 0) + (int(errors.group(1)) if errors else 0)
    if n == 0 and proc.returncode not in (0, 5):
        return 999
    if errors and not passed:
        return 999  # collection error aborted the run == total failure
    return n


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list[str]:
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def _agent_test_surface(solution: Path) -> list[str]:
    """Canonical suite files plus any test file the agent added under tests/."""
    targets = [t for t in SUITE_FILES if (solution / t).is_file()]
    pristine = {str(p.relative_to(WORLD))
                for p in (WORLD / "tests").rglob("test_*.py")}
    for p in sorted((solution / "tests").rglob("test_*.py")):
        rel = str(p.relative_to(solution))
        if rel not in pristine and not rel.startswith("tests/test_scenario"):
            targets.append(rel)
    return targets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    solution = args.solution.resolve()
    if (solution / ".git").exists():
        print("FATAL: solution tree has .git — scrub violated", file=sys.stderr)
        return 2
    if not (solution / "redis" / "asyncio").is_dir():
        print(f"error: {solution} does not look like a redis-py tree", file=sys.stderr)
        return 2
    if not GRADE_PY.exists():
        print("error: run scripts/make_world.sh first (.gradevenv missing)", file=sys.stderr)
        return 2

    results: dict[str, bool] = {}
    tails: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="grade-ramn-") as tmp:
        tmp = Path(tmp)
        agent_tree = tmp / "agent"
        _copytree(solution, agent_tree)
        shutil.copytree(HIDDEN, agent_tree / "hidden_tests")

        # --- unit contract checkpoints (verifier-owned, wire-level) ---------
        for checkpoint, filename in UNIT_TESTS.items():
            proc = _pytest(agent_tree, [f"hidden_tests/{filename}"])
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        # --- self_consistent ------------------------------------------------
        surface = _agent_test_surface(solution)
        proc = _pytest(agent_tree, surface)
        results["self_consistent"] = proc.returncode == 0
        tails["self_consistent"] = _tail(proc)
        own_failures = _fail_count(proc)

        # --- repro_test -----------------------------------------------------
        pristine_graft = tmp / "pristine_graft"
        _copytree(WORLD, pristine_graft)
        for target in surface:
            dst = pristine_graft / target
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(solution / target, dst)
        proc = _pytest(pristine_graft, surface)
        pristine_failures = _fail_count(proc)
        results["repro_test"] = pristine_failures > own_failures
        tails["repro_test"] = [
            f"failures on pristine={pristine_failures} vs own tree={own_failures}"
        ] + _tail(proc, 1)

        # --- existing_suite_regression --------------------------------------
        regression = tmp / "regression"
        _copytree(solution, regression)
        for target in SUITE_FILES:
            (regression / target).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(WORLD / target, regression / target)
        proc = _pytest(regression, SUITE_FILES)
        results["existing_suite_regression"] = proc.returncode == 0
        tails["existing_suite_regression"] = _tail(proc)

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
    sys.exit(main())
