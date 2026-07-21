#!/usr/bin/env bash
# Build the task world: pandera at the pre-fix commit, history scrubbed.
#
# The world is NOT committed to this repo (see .gitignore) — it is a real
# OSS checkout, reproducibly rebuilt from the pinned commit. Anti-leak: the
# entire .git history is removed, so the upstream fix (PR #2354, merged
# 2026-06-18) is unreachable — agents actively `git show` old commits to
# find fixes/verifiers, so a `reset --hard` alone is never enough.
#
# pandera uses setuptools_scm: with .git removed the version is underivable
# and every `pip install -e .` fails. The gradevenv install and the agent's
# environment both need SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA set.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
REPO="https://github.com/unionai-oss/pandera"
PRE_FIX_COMMIT="c909293bf541aacb031a1066444fe58c57273426"  # parent of squash-merge 334067992 (PR #2354)
export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA="0.31.2"

# scrub enforcement (runs before any early-exit): a pre-existing world must
# have no git history.
if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\" and rebuild." >&2
  exit 1
fi

if [ -d "$WORLD" ]; then
  echo "world already exists: $WORLD"
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git clone --quiet "$REPO" "$TMP/pandera"
git -C "$TMP/pandera" reset --hard --quiet "$PRE_FIX_COMMIT"
rm -rf "$TMP/pandera/.git"

mv "$TMP/pandera" "$WORLD"
echo "world built at $WORLD (pandera @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"

# --- scrub enforcement (do not remove) ------------------------------------
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf it." >&2
  exit 1
fi

# --- grading venv (host-side; the agent gets its own) ---------------------
# Deps ONLY — pandera itself is NOT installed here. grade.py imports the
# *solution's* pandera source via PYTHONPATH, so the graded code is the
# agent's, not a pinned install. (Installing pandera editable would let a
# PEP-660 finder shadow the solution tree.)
GRADEVENV="$TASK_DIR/gradevenv"
if [ ! -d "$GRADEVENV" ]; then
  echo "building grading venv (python3.11, deps-only) ..."
  python3.11 -m venv "$GRADEVENV"
  # shellcheck disable=SC1091
  . "$GRADEVENV/bin/activate"
  python -m pip install --quiet --upgrade pip
  pip install --quiet \
    "packaging>=20.0" pydantic typeguard typing_extensions "typing_inspect>=0.6.0" \
    "numpy>=1.24.4" "pandas>=2.1.1" "pyyaml>=5.1" pytest
  deactivate
  echo "gradevenv ready ($GRADEVENV)"
fi
echo "done."
