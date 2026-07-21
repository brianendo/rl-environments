#!/usr/bin/env bash
# Build the task world (anyio at the pre-fix commit, history scrubbed) and the
# grading venv. Neither is committed — both rebuild reproducibly.
#
# setuptools_scm trap (skill: common mistakes): after rm -rf .git the version
# is underivable, so every pip install of the world needs
#   SETUPTOOLS_SCM_PRETEND_VERSION_FOR_ANYIO=4.13.0
# — exported here for the gradevenv and documented in task.md for agents.
#
# Python: 3.13 (3.14 currently fails building the test group's cryptography
# dep on this platform). Prefers uv (handles interpreter discovery); falls
# back to python3.13 -m venv.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
GRADEVENV="$TASK_DIR/.gradevenv"
PRE_FIX_COMMIT="f32bfb89a7fb71fc24a1fc575f402b6a9f13cda0"  # parent of PR #1153 merge

export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_ANYIO=4.13.0

# scrub enforcement (before any early-exit): a pre-existing world must have
# no git history — agents git-show old commits to find the fix.
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — scrub violated" >&2
  exit 1
fi

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/agronholm/anyio "$TMP/anyio"
  git -C "$TMP/anyio" reset --hard --quiet "$PRE_FIX_COMMIT"
  rm -rf "$TMP/anyio/.git"
  mv "$TMP/anyio" "$WORLD"
  echo "world built at $WORLD (anyio @ ${PRE_FIX_COMMIT:0:9}, history scrubbed)"
fi

if [ ! -d "$GRADEVENV" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.13 "$GRADEVENV"
    PIP=(uv pip install --python "$GRADEVENV/bin/python")
    UNPIP=(uv pip uninstall --python "$GRADEVENV/bin/python")
  else
    python3.13 -m venv "$GRADEVENV"
    PIP=("$GRADEVENV/bin/pip" install)
    UNPIP=("$GRADEVENV/bin/pip" uninstall -y)
  fi
  # Full test toolchain (skill: deps-ONLY gradevenv breaks the repro
  # checkpoint): the [trio] extra plus the repo's PEP 735 `test` group.
  # Install editable to pull deps, then uninstall anyio itself: grading
  # imports from the graded tree via PYTHONPATH, and modern editable
  # installs use a meta-path finder that PYTHONPATH can NOT shadow.
  (cd "$WORLD" && "${PIP[@]}" -e ".[trio]" --group test)
  "${UNPIP[@]}" anyio
  # the editable install drops metadata into the world; keep it pristine
  # (grade.py injects its own plugin-metadata shim into graded trees)
  rm -rf "$WORLD/src/anyio.egg-info"
  echo "grading venv built at $GRADEVENV (deps only; anyio imports from PYTHONPATH)"
fi

# --- scrub enforcement (do not remove) ------------------------------------
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: world has .git after build" >&2
  exit 1
fi
echo "OK"
