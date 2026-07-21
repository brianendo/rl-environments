#!/usr/bin/env bash
# Build the container-native world image (prefect at pre-fix, scrubbed, deps
# installed). This REPLACES make_world.sh for this task — the "world" is the
# Docker image, because the host cannot run prefect (compiled-dep arch mismatch
# on macOS universal2). The agent run and grading also happen in-container.
set -euo pipefail
TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
docker build -t prefect-recorder-flush-death "$TASK_DIR/environment"
echo "image built: prefect-recorder-flush-death"
echo "grade a solution with: python3 $TASK_DIR/grade.py --solution <agent-prefect-tree>"
