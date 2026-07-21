"""Run-harness for a GENERATED SDUI task family (see generator.py).

Drives one agent across every difficulty level of a family and rolls the
results into a difficulty->score table, so a whole family calibrates in one
pass instead of task-by-task. Two modes:

  --model <name>      run `claude -p task.md` in a sandbox per level, grade,
                      archive transcript+diff+grade (real calibration).
  --solution-screen <path>
                      grade a FIXED screen JSON against every level (QA / dial
                      validation, no agent spend) — e.g. the oracle screen
                      should score ~1.0 across the ramp, a fail-soft-blank
                      screen should crater at the hard-gated levels.

Usage:
    <harness>/.venv/bin/python -m mosaic_harness.run_family FAMILY_DIR --model fable
    <harness>/.venv/bin/python -m mosaic_harness.run_family FAMILY_DIR \\
        --solution-screen oracle.json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mosaic_harness.task_grading import grade_world


def _level_tasks(family_dir: Path) -> list:
    """The per-level task dirs in a family, ordered by level."""
    tasks = [d for d in family_dir.iterdir() if d.is_dir() and (d / "task.md").is_file()]
    return sorted(tasks, key=lambda d: d.name)


def _screen_name(task_dir: Path) -> str:
    cfg = json.loads((task_dir / "hidden" / "grade_config.json").read_text())
    return cfg["screen_name"]


def _grade_fixed_screen(task_dir: Path, screen_json: dict) -> dict:
    """Grade a provided screen against a task (QA path — no agent)."""
    name = _screen_name(task_dir)
    with tempfile.TemporaryDirectory(prefix="run-family-") as tmp:
        sol = Path(tmp) / "solution"
        shutil.copytree(task_dir / "world", sol,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        screens = sol / "examples" / "screens"
        screens.mkdir(parents=True, exist_ok=True)
        (screens / f"{name}.json").write_text(json.dumps(screen_json))
        return grade_world(task_dir, sol)


def _run_agent(task_dir: Path, model: str) -> dict:
    """Run the agent in a sandbox world, grade, archive under runs/."""
    name = _screen_name(task_dir)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out_dir = task_dir / "runs" / f"{stamp}-{model}"
    out_dir.mkdir(parents=True, exist_ok=True)
    sandbox = Path(tempfile.mkdtemp(prefix="fam-run-"))
    shutil.copytree(task_dir / "world", sandbox, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    proc = subprocess.run(
        ["claude", "-p", (task_dir / "task.md").read_text(), "--model", model,
         "--permission-mode", "acceptEdits", "--output-format", "stream-json", "--verbose"],
        cwd=sandbox, capture_output=True, text=True,
    )
    (out_dir / "transcript.jsonl").write_text(proc.stdout)
    (out_dir / "agent-stderr.log").write_text(proc.stderr)
    report = grade_world(task_dir, sandbox)
    (out_dir / "grade.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def run_family(family_dir: Path, model: str = None, solution_screen: Path = None) -> list:
    screen_json = json.loads(solution_screen.read_text()) if solution_screen else None
    rows = []
    for task_dir in _level_tasks(family_dir):
        manifest = json.loads((task_dir / "difficulty_manifest.json").read_text())
        if model:
            report = _run_agent(task_dir, model)
        else:
            report = _grade_fixed_screen(task_dir, screen_json)
        rows.append({
            "level": manifest.get("level", task_dir.name),
            "levers": manifest.get("levers", []),
            "score": report["score"],
            "checkpoints": report["checkpoints"],
        })
    return rows


def _print_table(rows: list) -> None:
    print(f"\n{'LEVEL':6} {'SCORE':>6}  {'data_bind':>9} {'vis_struct':>10}  LEVERS")
    for r in rows:
        cp = r["checkpoints"]
        print(f"{r['level']:6} {r['score']:>6.2f}  {cp.get('data_binding', 0):>9.2f} "
              f"{cp.get('visual_structure', 0):>10.2f}  {', '.join(r['levers'])}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family_dir", type=Path)
    p.add_argument("--model", help="run `claude -p` per level with this model")
    p.add_argument("--solution-screen", type=Path,
                   help="grade this fixed screen JSON against every level (QA, no agent)")
    p.add_argument("--out", type=Path, help="write the rolled-up table JSON here")
    a = p.parse_args(argv)
    if not a.model and not a.solution_screen:
        p.error("pass --model (real run) or --solution-screen (QA)")

    rows = run_family(a.family_dir, model=a.model, solution_screen=a.solution_screen)
    _print_table(rows)
    out = a.out or (a.family_dir / "family_scores.json")
    out.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"\nrolled up -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
