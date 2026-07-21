#!/usr/bin/env python3
"""Grade a solution to prefect-recorder-flush-death (v1) — CONTAINER-NATIVE.

The host cannot run prefect (compiled-dep arch mismatch on macOS universal2), so
grading runs INSIDE the task's Docker image: the agent's `src/prefect` is mounted
over the image's editable install, the hidden contract is injected, and pytest
runs there. Build the image first:
    docker build -t prefect-recorder-flush-death tasks/.../environment

Usage:
    python3 grade.py --solution /path/to/agent-prefect-tree [--out grade.json]

The solution must contain `src/prefect/server/services/task_run_recorder.py`.
Checkpoints (v1 — f2p_contract wired; repro/no_regression are TODO, see CHANGELOG):

  f2p_contract  the hidden contract passes on the agent's code: after a persist
                failure drops one event, a later task-run event is still recorded
                (the periodic flush survived). Fails on the pre-fix tree.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
HIDDEN = TASK_DIR / "hidden"
IMAGE = "prefect-recorder-flush-death"

CONTRACT = "test_flush_survives_drops.py"

RUN = (
    "printf '[pytest]\\nasyncio_mode = auto\\n' > /tmp/m.ini && "
    f"python -m pytest /hidden/{CONTRACT} -c /tmp/m.ini --noconftest "
    "-p no:cacheprovider -q"
)


def _image_exists() -> bool:
    r = subprocess.run(["docker", "image", "inspect", IMAGE],
                       capture_output=True, text=True)
    return r.returncode == 0


def _run_contract(solution: Path) -> subprocess.CompletedProcess:
    src = solution / "src" / "prefect"
    return subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none",
            "-v", f"{src}:/repo/src/prefect:ro",
            "-v", f"{HIDDEN}:/hidden:ro",
            IMAGE, "bash", "-lc", RUN,
        ],
        capture_output=True, text=True, timeout=600,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    solution = args.solution.resolve()
    if not (solution / "src" / "prefect" / "server" / "services" / "task_run_recorder.py").is_file():
        print(f"error: {solution} is not a prefect tree (src/prefect/...)", file=sys.stderr)
        return 2
    if not _image_exists():
        print(f"error: image '{IMAGE}' not built — "
              f"docker build -t {IMAGE} {TASK_DIR / 'environment'}", file=sys.stderr)
        return 2

    proc = _run_contract(solution)
    passed = proc.returncode == 0
    results = {"f2p_contract": passed}
    weights = {"f2p_contract": 1.0}  # v1: contract-only until repro/no_regression wired
    score = round(sum(weights[k] for k, ok in results.items() if ok), 2)

    report = {
        "task_version": 1,
        "score": score,
        "checkpoints": results,
        "weights": weights,
        "tail": (proc.stdout + proc.stderr).strip().splitlines()[-4:],
    }
    print(json.dumps(report, indent=2))
    print(f"\nSCORE: {score:.2f} — {'PASS' if score == 1.0 else 'FAIL'}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
