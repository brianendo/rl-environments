#!/usr/bin/env python3
"""Grade a solution to the order-confirmation visual-fidelity task (v1).

Usage (must run under the harness venv — Playwright is required):
    ../../harness/.venv/bin/python grade.py --solution /path/to/agent-world [--out grade.json]

Thin wrapper: the grading contract and implementation live in
mosaic_harness.task_grading (config: hidden/grade_config.json). The design —
restore-then-grade, present-checks + SSIM under the mock payload, position-
free binding checks under a hidden payload — is documented there.
"""
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK_DIR.parent.parent / "harness"))

from mosaic_harness.task_grading import main_cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(main_cli(TASK_DIR))
