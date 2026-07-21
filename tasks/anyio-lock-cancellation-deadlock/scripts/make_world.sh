#!/usr/bin/env bash
# Build the task world (anyio at the pre-fix commit, history scrubbed) and
# the grading venv. Neither is committed — both rebuild from the pinned commit.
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
PRE_FIX_COMMIT="d517ee1d41080073cc244d8adebf822a08b762de"

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/agronholm/anyio "$TMP/anyio"
  git -C "$TMP/anyio" reset --hard --quiet "$PRE_FIX_COMMIT"
  rm -rf "$TMP/anyio/.git"
  mv "$TMP/anyio" "$WORLD"
  echo "world built at $WORLD (anyio @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"
else
  echo "world already exists: $WORLD"
fi

if [ ! -d "$GRADEVENV" ]; then
  python3.11 -m venv "$GRADEVENV"
  # PYTHONPATH at grade time points at <tree>/src, shadowing this install
  # anyio versions via setuptools_scm; the scrubbed world has no .git, so
  # pin a pretend version (any PEP440 value works; tests never read it)
  SETUPTOOLS_SCM_PRETEND_VERSION_FOR_ANYIO=4.11.0 \
    "$GRADEVENV/bin/pip" install -q -e "$WORLD" pytest pytest-timeout trio \
    pytest-mock hypothesis trustme uvloop truststore exceptiongroup blockbuster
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
