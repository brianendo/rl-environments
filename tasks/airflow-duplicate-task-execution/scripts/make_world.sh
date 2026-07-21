#!/usr/bin/env bash
# Build the task world: apache/airflow at the pre-fix commit (parent of
# 3b188b904fbb, upstream PR #65594), history scrubbed, plus the grading venv
# (uv workspace sync INSIDE the world; world/.venv is excluded from agent
# sandboxes by run_agent.sh — agents build their own env per instructions).
# Requires uv >= 0.11 (older uv cannot parse airflow's pyproject).
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"

# scrub enforcement (runs before any early-exit): a pre-existing world must
# have no git history — agents git-show old commits to find the fix.
if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\" and rebuild." >&2
  exit 1
fi
PRE_FIX_COMMIT="db7eab3"   # parent of 3b188b904fbb9525e17173f6ef1f5e5d388a75fc

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/apache/airflow.git "$TMP/airflow"
  git -C "$TMP/airflow" reset --hard --quiet \
    "$(git -C "$TMP/airflow" rev-parse 3b188b904fbb9525e17173f6ef1f5e5d388a75fc^)"
  rm -rf "$TMP/airflow/.git"
  mv "$TMP/airflow" "$WORLD"
  echo "world built at $WORLD"
fi

if [ ! -d "$WORLD/.venv" ]; then
  (cd "$WORLD" && uv sync --quiet)
  echo "grading venv built at $WORLD/.venv"
fi

# --- scrub enforcement (do not remove) ------------------------------------
# The world MUST have no git history: agents actively `git show` old commits
# to find the fix/verifier (opus did exactly this, 2026-07-10). Fail loud
# rather than ever run against an unscrubbed tree.
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf it." >&2
  exit 1
fi
