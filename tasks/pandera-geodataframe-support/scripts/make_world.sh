#!/usr/bin/env bash
# Build the task world (pandera at the pre-fix commit, history scrubbed) and
# the grading venv. Neither is committed — both rebuild reproducibly.
#
# setuptools_scm trap (skill: common mistakes): after rm -rf .git the version
# is underivable, so every pip install needs
#   SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.0.1
# — exported here for the gradevenv and documented in task.md for agents.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
GRADEVENV="$TASK_DIR/.gradevenv"
PRE_FIX_COMMIT="edc0835f7987b4bbb8235febba6aaab49210a196"  # parent of PR #2273 merge

export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.0.1

# scrub enforcement (before any early-exit): a pre-existing world must have
# no git history — agents git-show old commits to find the fix.
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — scrub violated" >&2
  exit 1
fi

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/unionai-oss/pandera "$TMP/pandera"
  git -C "$TMP/pandera" reset --hard --quiet "$PRE_FIX_COMMIT"
  rm -rf "$TMP/pandera/.git"
  mv "$TMP/pandera" "$WORLD"
  echo "world built at $WORLD (pandera @ ${PRE_FIX_COMMIT:0:9}, history scrubbed)"
fi

if [ ! -d "$GRADEVENV" ]; then
  python3 -m venv "$GRADEVENV"
  # Full geopandas + test toolchain (skill: deps-ONLY gradevenv breaks the
  # repro checkpoint). Install -e to pull deps, then uninstall pandera itself:
  # grading shadows via PYTHONPATH, and modern editable installs use a meta
  # path finder that PYTHONPATH can NOT shadow.
  # geopandas + io + strategies extras: agents legitimately test yaml/json IO
  # (a pyyaml-less gradevenv failed a valid agent yaml test — CHANGELOG v2)
  "$GRADEVENV/bin/pip" install -q -e "$WORLD[geopandas,io,strategies]" \
    pytest pytest-timeout hypothesis pyyaml frictionless black
  "$GRADEVENV/bin/pip" uninstall -q -y pandera
  echo "grading venv built at $GRADEVENV (deps only; pandera import comes from PYTHONPATH)"
fi

# --- scrub enforcement (do not remove) ------------------------------------
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: world has .git after build" >&2
  exit 1
fi
echo "OK"
