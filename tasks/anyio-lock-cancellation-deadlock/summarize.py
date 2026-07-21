#!/usr/bin/env python3
"""Summarize archived runs: per-run scores, and per (model, version) stats.

Usage: python3 summarize.py
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

RUNS = Path(__file__).resolve().parent / "runs"


def main() -> None:
    rows = []
    for run_dir in sorted(RUNS.iterdir()):
        grade_file = run_dir / "grade.json"
        meta_file = run_dir / "meta.json"
        if not grade_file.is_file():
            continue
        grade = json.loads(grade_file.read_text())
        meta = json.loads(meta_file.read_text()) if meta_file.is_file() else {}
        model = str(meta.get("model", "?")).split()[0]
        version = meta.get("task_version", grade.get("task_version", "?"))
        failed = [
            k for k, ok in (grade.get("checkpoints") or grade.get("checks", {})).items() if not ok
        ]
        rows.append(
            {
                "run": run_dir.name,
                "model": model,
                "version": version,
                "score": grade["score"],
                "failed_checkpoints": failed,
            }
        )

    print(f"{'RUN':<34} {'MODEL':<8} {'VER':<4} {'SCORE':>6}  FAILED CHECKPOINTS")
    for r in rows:
        print(
            f"{r['run']:<34} {r['model']:<8} {str(r['version']):<4} "
            f"{r['score']:>6.2f}  {', '.join(r['failed_checkpoints']) or '-'}"
        )

    groups: dict[tuple, list[float]] = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["version"])].append(r["score"])

    print("\nPER MODEL+VERSION")
    for (model, version), scores in sorted(groups.items(), key=str):
        n = len(scores)
        solves = sum(1 for s in scores if s == 1.0)
        mean = sum(scores) / n
        pass_all = "yes" if solves == n else "no"
        print(
            f"  {model} v{version}: n={n} mean={mean:.2f} "
            f"solve_rate={solves}/{n} pass^{n}={'1.0' if pass_all == 'yes' else '0.0'}"
        )


if __name__ == "__main__":
    main()
