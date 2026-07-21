"""Shared task grader: config-driven grading so N tasks share one implementation.

Uses the real order-confirmation-fidelity task as the fixture — its ground
truth must grade 1.00 and a missing screen must not crash.
"""
import json
import shutil
from pathlib import Path

import pytest

from mosaic_harness.task_grading import grade_world

TASK = Path(__file__).resolve().parent.parent.parent / "tasks" / "order-confirmation-fidelity"


@pytest.fixture()
def truth_solution(tmp_path):
    solution = tmp_path / "solution"
    shutil.copytree(TASK / "world", solution,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    shutil.copy(TASK / "hidden" / "ground_truth.json",
                solution / "examples" / "screens" / "order_confirmation.json")
    return solution


def test_ground_truth_scores_one(truth_solution):
    report = grade_world(TASK, truth_solution)
    assert report["score"] == 1.0
    assert all(v == 1.0 for v in report["checkpoints"].values()), report["checkpoints"]


def test_missing_screen_scores_guarded_only(tmp_path):
    solution = tmp_path / "solution"
    shutil.copytree(TASK / "world", solution,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    report = grade_world(TASK, solution)
    assert report["checkpoints"]["guarded_files_untouched"] == 1.0
    assert report["checkpoints"]["visual_structure"] == 0.0
    assert report["score"] == pytest.approx(0.10, abs=0.001)
