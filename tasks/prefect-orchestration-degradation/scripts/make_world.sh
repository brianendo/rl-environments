#!/usr/bin/env bash
# Build the composite world: prefect at the common pre-fix base where all the
# bundled bugs are present, history scrubbed. HOST task (arm64): prefect runs
# natively via `arch -arm64 python3.11 -m venv` (the earlier "arch mismatch" was
# a venv-mode fluke). The world's venv installs prefect EDITABLE so the agent
# can run tests; grade.py runs the hidden contracts against the solution.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
REPO="https://github.com/PrefectHQ/prefect"
BASE="9c421de26af8e6bda6fa84cc0b3389d96e34e1f7"  # parent of 00b6dc3c (B merge); all bundled bugs present

if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — not scrubbed. rm -rf \"$WORLD\"." >&2; exit 1
fi
if [ -d "$WORLD" ]; then echo "world already exists: $WORLD"; exit 0; fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git clone --quiet "$REPO" "$TMP/prefect"
git -C "$TMP/prefect" reset --hard --quiet "$BASE"
rm -rf "$TMP/prefect/.git"
mv "$TMP/prefect" "$WORLD"
echo "world built at $WORLD (prefect @ ${BASE:0:12}, history scrubbed)"
if [ -e "$WORLD/.git" ]; then echo "FATAL: $WORLD/.git exists." >&2; exit 1; fi

# arm64 venv with prefect editable + the contracts' test deps
if [ ! -d "$WORLD/.venv" ]; then
  echo "installing prefect (arm64, editable) — heavy, ~3 min ..."
  arch -arm64 python3.11 -m venv "$WORLD/.venv"
  # shellcheck disable=SC1091
  . "$WORLD/.venv/bin/activate"
  arch -arm64 pip install --quiet -e "$WORLD" pytest pytest-asyncio websockets
  deactivate
fi
echo "done. (agent works in a sandbox copy; deps already installed editable)"
