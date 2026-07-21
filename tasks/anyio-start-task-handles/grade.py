#!/usr/bin/env python3
"""Grade a solution to the anyio-start-task-handles task (v1).

Usage: python3 grade.py --solution /path/to/agent-anyio-tree [--out grade.json]
Test runs use the task's .gradevenv (deps only — anyio itself imports from
the graded tree via PYTHONPATH=<tree>/src; make_world.sh uninstalls the
editable anyio precisely so the venv's meta-path finder can't shadow the
tree under grade).

Real-repo FEATURE task (PR #1153 / issue #332 lineage). Verifier owns all
graded tests: 34 hidden contract tests (both backends) written from the
ticket's ask — 34/34 on the canonical fix AND on a deliberately different
second implementation; the discriminating files fail at the pre-fix parent
(gated 2026-07-20). Delegation-lane: one checkpoint per unit so
brief-constraint failures attribute per unit.

Checkpoints:
  handle_start_soon 0.15  start_soon() returns a working handle
  handle_start      0.15  start(return_handle=True) + start_value + backcompat
  sync_wrapper      0.10  sync callable start path + double-started raises
  error_contract    0.10  unified not-a-coroutine TypeError + inactive-group
  repro_test        0.20  agent's tests fail MORE on the pristine pre-feature
                          tree than on their own tree
  self_consistent   0.10  agent's tree passes the agent's own test surface
  existing_suite_regression 0.20  PRISTINE test_taskgroups+test_from_thread
                          pass on the agent's tree, minus the two tests the
                          canonical PR itself restructures (exception-shape
                          changes: test_start_exception_delivery,
                          test_cancelscope_exit_in_wrong_task) — grading
                          against pristine copies is also the anti-tamper.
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
    "handle_start_soon": 0.15,
    "handle_start": 0.15,
    "sync_wrapper": 0.10,
    "error_contract": 0.10,
    "repro_test": 0.20,
    "self_consistent": 0.10,
    "existing_suite_regression": 0.20,
}
UNIT_TESTS = {
    "handle_start_soon": "test_handle_start_soon.py",
    "handle_start": "test_handle_start.py",
    "sync_wrapper": "test_start_sync_wrapper.py",
    "error_contract": "test_error_contract.py",
}
SUITE_FILES = ["tests/test_taskgroups.py", "tests/test_from_thread.py"]
REGRESSION_DESELECT = [
    "tests/test_taskgroups.py::test_start_exception_delivery",
    "tests/test_taskgroups.py::test_cancelscope_exit_in_wrong_task",
]


def _copytree(src: Path, dst: Path) -> None:
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv",
                                      "*.egg-info"),
    )
    _ensure_plugin_metadata(dst)


def _ensure_plugin_metadata(tree: Path) -> None:
    """anyio is uninstalled from the gradevenv (so the tree can't be shadowed),
    but pytest resolves the repo's `-p anyio` addopt through entry-point
    metadata. Provide a minimal metadata shim on the tree's import path so
    plugin resolution never depends on what the agent's install left behind."""
    egg = tree / "src" / "anyio.egg-info"
    egg.mkdir(parents=True, exist_ok=True)
    (egg / "PKG-INFO").write_text(
        "Metadata-Version: 2.1\nName: anyio\nVersion: 4.13.0\n")
    (egg / "entry_points.txt").write_text(
        "[pytest11]\nanyio = anyio.pytest_plugin\n")
    (egg / "top_level.txt").write_text("anyio\n")


def _pytest(tree: Path, targets: list[str], extra: list[str] | None = None,
            timeout: int = 900) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tree / "src")
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [str(GRADE_PY), "-m", "pytest", *targets, "-q", "-p", "no:cacheprovider",
         "--timeout", "120", *(extra or [])],
        cwd=tree, capture_output=True, text=True, timeout=timeout, env=env,
    )


def _fail_count(proc: subprocess.CompletedProcess) -> int:
    out = proc.stdout + proc.stderr
    failed = re.search(r"(\d+) failed", out)
    errors = re.search(r"(\d+) error", out)
    passed = re.search(r"(\d+) passed", out)
    n = (int(failed.group(1)) if failed else 0) + (int(errors.group(1)) if errors else 0)
    if n == 0 and proc.returncode not in (0, 5):
        return 999  # crashed with no parseable counts == everything failing
    if errors and not passed:
        # collection error aborted the run (e.g. the agent's tests import the
        # new API on the pre-feature tree): nothing ran => total failure
        return 999
    return n


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list[str]:
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def _agent_test_surface(solution: Path) -> list[str]:
    """The two canonical suite files plus any test file the agent added."""
    targets = [t for t in SUITE_FILES if (solution / t).is_file()]
    pristine = {p.name for p in (WORLD / "tests").glob("test_*.py")}
    for p in sorted((solution / "tests").glob("test_*.py")):
        if p.name not in pristine:
            targets.append(f"tests/{p.name}")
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
    if not (solution / "src" / "anyio").is_dir():
        print(f"error: {solution} does not look like an anyio tree", file=sys.stderr)
        return 2
    if not GRADE_PY.exists():
        print("error: run scripts/make_world.sh first (.gradevenv missing)", file=sys.stderr)
        return 2

    results: dict[str, bool] = {}
    tails: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="grade-ath-") as tmp:
        tmp = Path(tmp)
        agent_tree = tmp / "agent"
        _copytree(solution, agent_tree)
        shutil.copytree(HIDDEN, agent_tree / "hidden_tests")

        # --- unit contract checkpoints (verifier-owned) ---------------------
        for checkpoint, filename in UNIT_TESTS.items():
            proc = _pytest(agent_tree, [f"hidden_tests/{filename}"])
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        # --- self_consistent: agent tree passes agent's own test surface ----
        surface = _agent_test_surface(solution)
        proc = _pytest(agent_tree, surface)
        results["self_consistent"] = proc.returncode == 0
        tails["self_consistent"] = _tail(proc)
        own_failures = _fail_count(proc)

        # --- repro_test: agent's tests must fail MORE on the pristine tree --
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

        # --- existing_suite_regression: pristine suite on agent tree --------
        regression = tmp / "regression"
        _copytree(solution, regression)
        for target in SUITE_FILES:
            shutil.copy2(WORLD / target, regression / target)
        deselects: list[str] = []
        for d in REGRESSION_DESELECT:
            deselects += ["--deselect", d]
        proc = _pytest(regression, SUITE_FILES, extra=deselects)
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
