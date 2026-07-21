#!/usr/bin/env bash
# Build the task world: pandera at the pre-fix commit for PR #2400, history
# scrubbed. World gitignored, rebuilt from the pinned commit. pandera uses
# setuptools_scm, so the scrubbed world needs SETUPTOOLS_SCM_PRETEND_VERSION.
# arm64 venv (universal2 python3.11 otherwise picks x86_64 wheels).
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
REPO="https://github.com/unionai-oss/pandera"
PRE_FIX_COMMIT="e8705718a5dbc54e2de6be70cfd2ff8b08f0d234"  # parent of merge 1cfda4b4 (PR #2400)
export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA="0.32.2"

if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\"." >&2; exit 1
fi
if [ -d "$WORLD" ]; then echo "world already exists: $WORLD"; exit 0; fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git clone --quiet "$REPO" "$TMP/pandera"
git -C "$TMP/pandera" reset --hard --quiet "$PRE_FIX_COMMIT"
rm -rf "$TMP/pandera/.git"
mv "$TMP/pandera" "$WORLD"
echo "world built at $WORLD (pandera @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"
if [ -e "$WORLD/.git" ]; then echo "FATAL: $WORLD/.git exists." >&2; exit 1; fi

# --- grading venv (deps-only, arm64; import solution's pandera via PYTHONPATH) --
GRADEVENV="$TASK_DIR/gradevenv"
if [ ! -d "$GRADEVENV" ]; then
  echo "building grading venv (arm64 python3.11, deps-only) ..."
  arch -arm64 python3.11 -m venv "$GRADEVENV"
  # shellcheck disable=SC1091
  . "$GRADEVENV/bin/activate"
  arch -arm64 python -m pip install --quiet --upgrade pip
  arch -arm64 pip install --quiet \
    "packaging>=20.0" pydantic typeguard typing_extensions "typing_inspect>=0.6.0" \
    "numpy>=1.24.4" "pandas>=2.1.1" pytest
  deactivate
  echo "gradevenv ready ($GRADEVENV)"
fi
echo "done."
