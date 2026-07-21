#!/usr/bin/env bash
# Build the task world (celery at the pre-fix commit, history scrubbed) and
# the grading venv (celery deps for hermetic pytest runs via PYTHONPATH).
# Neither is committed — both rebuild reproducibly from the pinned commit.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"

# scrub enforcement (runs before any early-exit): a pre-existing world must
# have no git history — agents git-show old commits to find the fix.
if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\" and rebuild." >&2
  exit 1
fi
GRADEVENV="$TASK_DIR/.gradevenv"
PRE_FIX_COMMIT="b313b6412b4fb382fe16471c7c437cc053290477"

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/celery/celery "$TMP/celery"
  git -C "$TMP/celery" reset --hard --quiet "$PRE_FIX_COMMIT"
  rm -rf "$TMP/celery/.git"
  mv "$TMP/celery" "$WORLD"
  echo "world built at $WORLD (celery @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"
else
  echo "world already exists: $WORLD"
fi

if [ ! -d "$GRADEVENV" ]; then
  python3.11 -m venv "$GRADEVENV"
  # -e install pulls celery's runtime deps; PYTHONPATH at grade time shadows
  # this celery with the graded tree (same version, agents don't change deps)
  "$GRADEVENV/bin/pip" install -q -e "$WORLD" pytest pytest-timeout
  echo "grading venv built at $GRADEVENV"
else
  echo "grading venv already exists: $GRADEVENV"
fi

# --- scrub enforcement (do not remove) ------------------------------------
# The world MUST have no git history: agents actively `git show` old commits
# to find the fix/verifier (opus did exactly this, 2026-07-10). Fail loud
# rather than ever run against an unscrubbed tree.
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf it." >&2
  exit 1
fi
