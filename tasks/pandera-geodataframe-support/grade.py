#!/usr/bin/env python3
"""Grade a solution to the pandera-geodataframe-support task (v1).

Usage: python3 grade.py --solution /path/to/agent-pandera-tree [--out grade.json]
Test runs use the task's .gradevenv (deps only — pandera itself imports from
the graded tree via PYTHONPATH; make_world.sh uninstalls the editable pandera
precisely so the venv's meta-path finder can't shadow the tree under grade).

Real-repo FEATURE task (PR #2273 / issue #2263). Grading policy (v3): the
verifier owns all graded tests. Unit checkpoints are behavioral contract
tests written from the issue's ask — 9/9 pass on the canonical fix, 9/9 fail
on the pre-fix tree (gated 2026-07-17). Delegation-lane: one checkpoint per
implementation unit so brief-constraint failures attribute per unit.

Checkpoints (weights in task.toml, mirrored here):
  core_schema      0.15  GeoDataFrameSchema validate -> GeoDataFrame+CRS
  core_model       0.10  GeoDataFrameModel same contract
  io_roundtrip     0.15  to_json/from_json keeps geo validation working
  infer_schema     0.10  pandera.geopandas.infer_schema works end-to-end
  pydantic_field   0.10  geo model as pydantic field (accept + reject)
  repro_test       0.20  agent's tests/geopandas fail MORE on the pristine
                         pre-feature tree than on their own tree
  self_consistent  0.10  agent's tree passes agent's tests/geopandas
  existing_suite_regression 0.10  pristine tests/geopandas still pass on
                         the agent's tree (ticket: existing behavior untouched).
                         This is also the anti-tamper guard: agents are graded
                         against the PRISTINE existing tests, so weakening
                         their local copies buys nothing. (A line-subsequence
                         untampered check was removed in QA: the canonical
                         maintainer PR itself restructures existing test lines
                         and scored 0.95 — see CHANGELOG.)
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
    "core_schema": 0.15,
    "core_model": 0.10,
    "io_roundtrip": 0.15,
    "infer_schema": 0.10,
    "pydantic_field": 0.10,
    "repro_test": 0.20,
    "self_consistent": 0.10,
    "existing_suite_regression": 0.10,
}
UNIT_TESTS = {
    "core_schema": "test_geo_schema.py",
    "core_model": "test_geo_model.py",
    "io_roundtrip": "test_geo_io.py",
    "infer_schema": "test_geo_infer.py",
    "pydantic_field": "test_geo_pydantic.py",
}
TESTS_DIR = "tests/geopandas"


def _copytree(src: Path, dst: Path) -> None:
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv",
                                      "*.egg-info"),
    )


def _lines_are_subsequence(pristine: list[str], submitted: list[str]) -> bool:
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


def _pytest(tree: Path, target: str, timeout: int = 600) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tree)
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [str(GRADE_PY), "-m", "pytest", target, "-q", "-p", "no:cacheprovider"],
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
        # new module on the pre-feature tree): nothing ran => total failure,
        # not "1 error" (v2 fix — this silently cancelled repro_test in v1)
        return 999
    return n


def _tail(proc: subprocess.CompletedProcess, n: int = 3) -> list[str]:
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[-n:]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    solution = args.solution.resolve()
    if (solution / ".git").exists():
        print("FATAL: solution tree has .git — scrub violated", file=sys.stderr)
        return 2
    if not (solution / "pandera").is_dir():
        print(f"error: {solution} does not look like a pandera tree", file=sys.stderr)
        return 2
    if not GRADE_PY.exists():
        print("error: run scripts/make_world.sh first (.gradevenv missing)", file=sys.stderr)
        return 2

    results: dict[str, bool] = {}
    tails: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="grade-pgs-") as tmp:
        tmp = Path(tmp)
        agent_tree = tmp / "agent"
        _copytree(solution, agent_tree)
        shutil.copytree(HIDDEN, agent_tree / "hidden_tests")

        # --- unit contract checkpoints (verifier-owned) ---------------------
        for checkpoint, filename in UNIT_TESTS.items():
            proc = _pytest(agent_tree, f"hidden_tests/{filename}")
            results[checkpoint] = proc.returncode == 0
            tails[checkpoint] = _tail(proc)

        # --- self_consistent: agent's tree passes agent's geo tests ---------
        proc = _pytest(agent_tree, TESTS_DIR)
        results["self_consistent"] = proc.returncode == 0
        tails["self_consistent"] = _tail(proc)
        own_failures = _fail_count(proc)

        # --- repro_test: agent's tests must fail MORE on the pristine tree --
        pristine_graft = tmp / "pristine_graft"
        _copytree(WORLD, pristine_graft)
        graft_dst = pristine_graft / TESTS_DIR
        if graft_dst.exists():
            shutil.rmtree(graft_dst)
        agent_tests = solution / TESTS_DIR
        if agent_tests.is_dir():
            shutil.copytree(agent_tests, graft_dst)
            proc = _pytest(pristine_graft, TESTS_DIR)
            pristine_failures = _fail_count(proc)
            results["repro_test"] = pristine_failures > own_failures
            tails["repro_test"] = [
                f"failures on pristine={pristine_failures} vs own tree={own_failures}"
            ] + _tail(proc, 1)
        else:
            results["repro_test"] = False
            tails["repro_test"] = ["agent has no tests/geopandas directory"]

        # --- existing_suite_regression: pristine geo tests on agent tree ----
        regression = tmp / "regression"
        _copytree(solution, regression)
        reg_tests = regression / TESTS_DIR
        if reg_tests.exists():
            shutil.rmtree(reg_tests)
        shutil.copytree(WORLD / TESTS_DIR, reg_tests)
        proc = _pytest(regression, TESTS_DIR)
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
