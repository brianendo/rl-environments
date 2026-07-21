#!/usr/bin/env bash
# Build the task world (redis-py at the pre-fix commit, history scrubbed) and
# the grading venv. Neither is committed — both rebuild reproducibly.
# Version is static in redis/__init__.py — no setuptools_scm concerns.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
GRADEVENV="$TASK_DIR/.gradevenv"
PRE_FIX_COMMIT="102955932afde7c2c7c375d4c6ef987bc1420059"  # parent of #4177 merge

# scrub enforcement (before any early-exit)
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — scrub violated" >&2
  exit 1
fi

if [ ! -d "$WORLD" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --quiet https://github.com/redis/redis-py "$TMP/redis-py"
  git -C "$TMP/redis-py" reset --hard --quiet "$PRE_FIX_COMMIT"
  rm -rf "$TMP/redis-py/.git"
  mv "$TMP/redis-py" "$WORLD"
  echo "world built at $WORLD (redis-py @ ${PRE_FIX_COMMIT:0:9}, history scrubbed)"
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
  # Full dev toolchain, then uninstall redis itself: grading imports the
  # graded tree via PYTHONPATH, which an installed dist would shadow.
  (cd "$WORLD" && "${PIP[@]}" -e . -r dev_requirements.txt)
  "${UNPIP[@]}" redis
  rm -rf "$WORLD"/*.egg-info "$WORLD"/redis.egg-info
  echo "grading venv built at $GRADEVENV (deps only; redis imports from PYTHONPATH)"
fi

if [ -e "$WORLD/.git" ]; then
  echo "FATAL: world has .git after build" >&2
  exit 1
fi
echo "OK"
