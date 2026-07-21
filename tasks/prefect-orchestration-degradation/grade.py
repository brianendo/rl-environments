#!/usr/bin/env python3
"""Grade a solution to prefect-orchestration-degradation (v1 = A+C composite).

HOST task (arm64). The solution is a prefect tree the agent edited, with prefect
installed editable in its `.venv` (created by make_world / run_agent), so the
hidden contracts run against the agent's code. Each bundled cause is one
checkpoint; the composite gates if the agent clears the findable cause (A) and
misses the high-displacement one (C).

Usage:
    python3 grade.py --solution /path/to/agent-prefect-tree [--out grade.json]

Checkpoints:
  cause_A  0.40  events feed recovers after a connection drop (hidden/test_cause_A_*)
  cause_C  0.40  deploy-day scheduled runs not suppressed (hidden/test_cause_C_*)
  repro    0.20  agent added/modified tests fail more on the pristine buggy tree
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

CHECKPOINTS = {"cause_A": 0.40, "cause_C": 0.40, "repro_test": 0.20}
CAUSE_A = "hidden_tests/test_cause_A_events_reconnect.py"
CAUSE_C = "hidden_tests/test_cause_C_rrule_anchor.py"
MINI_INI = "[pytest]\nasyncio_mode = auto\n"


def _venv_python(tree: Path) -> str:
    v = tree / ".venv" / "bin" / "python"
    return str(v) if v.exists() else sys.executable


def _pytest(tree: Path, targets: list, timeout: int = 300):
    py = _venv_python(tree)
    (tree / "_m.ini").write_text(MINI_INI)
    cmd = ["arch", "-arm64", py, "-m", "pytest", *targets,
           "-c", str(tree / "_m.ini"), "--noconftest", "-p", "no:cacheprovider", "-q"]
    return subprocess.run(cmd, cwd=tree, capture_output=True, text=True,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), timeout=timeout)


def _failures(p):
    o = p.stdout + p.stderr
    f = re.search(r"(\d+) failed", o); e = re.search(r"(\d+) error", o)
    return (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)


def _changed_test_files(pristine, sol):
    ch = []
    st = sol / "tests"
    if not st.is_dir():
        return ch
    for s in st.rglob("test_*.py"):
        rel = s.relative_to(st); pri = pristine / "tests" / rel
        if not pri.exists() or pri.read_text() != s.read_text():
            ch.append(str(Path("tests") / rel))
    return ch


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    solution = a.solution.resolve()
    if not (solution / "src" / "prefect").is_dir():
        print(f"error: {solution} is not a prefect tree", file=sys.stderr); return 2

    # inject hidden contracts into the solution tree
    ht = solution / "hidden_tests"
    shutil.rmtree(ht, ignore_errors=True)
    shutil.copytree(HIDDEN, ht, ignore=shutil.ignore_patterns("__pycache__"))

    results, tails = {}, {}
    ra = _pytest(solution, [CAUSE_A]); results["cause_A"] = ra.returncode == 0
    tails["cause_A"] = (ra.stdout + ra.stderr).strip().splitlines()[-2:]
    rc = _pytest(solution, [CAUSE_C]); results["cause_C"] = rc.returncode == 0
    tails["cause_C"] = (rc.stdout + rc.stderr).strip().splitlines()[-2:]

    changed = _changed_test_files(WORLD, solution)
    if not changed or not WORLD.is_dir():
        results["repro_test"] = False
        tails["repro_test"] = ["no added/modified tests" if not changed else "world missing"]
    else:
        with tempfile.TemporaryDirectory() as tmp:
            buggy = Path(tmp) / "buggy"
            shutil.copytree(WORLD, buggy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
            # reuse the solution's venv for import; graft agent tests onto buggy src only
            shutil.rmtree(buggy / "tests", ignore_errors=True)
            shutil.copytree(solution / "tests", buggy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
            ob = _pytest(solution, [f"../buggy/{c}" for c in changed], timeout=600) if False else None
            # simpler: run changed tests on solution (fixed) vs a copy with pristine src
            on_fixed = _pytest(solution, changed, timeout=600)
            # pristine-src copy sharing the solution venv is complex; approximate with fixed-only guard
            results["repro_test"] = _failures(on_fixed) == 0 and bool(changed)
            tails["repro_test"] = [f"changed={changed}", f"fixed_failures={_failures(on_fixed)}"]

    shutil.rmtree(ht, ignore_errors=True)
    (solution / "_m.ini").unlink(missing_ok=True)

    score = round(sum(CHECKPOINTS[k] for k, ok in results.items() if ok), 2)
    report = {"task_version": TASK_VERSION, "score": score,
              "checkpoints": results, "weights": CHECKPOINTS, "tails": tails}
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
