#!/usr/bin/env bash
# Build the task world: pydantic at the pre-fix commit, history scrubbed.
#
# World is gitignored, rebuilt from the pinned commit (never vendored). Anti-leak:
# `rm -rf .git` — agents `git show` old commits to find fixes; upstream PR #13391
# (merged 2026-07-03, post-cutoff) must be unreachable. pydantic's version is
# STATIC in pydantic/version.py (hatch, not git-derived), so the scrub is safe
# with no pretend-version workaround.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
REPO="https://github.com/pydantic/pydantic"
PRE_FIX_COMMIT="9dc25d6b97303ad9587051e90584489b16fa54c5"  # parent of squash-merge 85b70e91 (PR #13391)

if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\" and rebuild." >&2
  exit 1
fi
if [ -d "$WORLD" ]; then
  echo "world already exists: $WORLD"; exit 0
fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git clone --quiet "$REPO" "$TMP/pydantic"
git -C "$TMP/pydantic" reset --hard --quiet "$PRE_FIX_COMMIT"
rm -rf "$TMP/pydantic/.git"
mv "$TMP/pydantic" "$WORLD"
echo "world built at $WORLD (pydantic @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"

if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf it." >&2; exit 1
fi

# --- grading venv (deps ONLY — pydantic itself imported from the solution via
# --- PYTHONPATH, so the graded code is the agent's, not a pinned install) ----
GRADEVENV="$TASK_DIR/gradevenv"
if [ ! -d "$GRADEVENV" ]; then
  echo "building grading venv (python3.11, deps-only) ..."
  python3.11 -m venv "$GRADEVENV"
  # shellcheck disable=SC1091
  . "$GRADEVENV/bin/activate"
  python -m pip install --quiet --upgrade pip
  # Runtime deps + pydantic's FULL test toolchain. The repro checkpoint runs the
  # agent's whole modified test file, which pulls in the repo's test plugins
  # (conftest autouse-validates schemas via jsonschema; test_generics.py uses
  # pytest-mock and the pytest-run-parallel `thread_unsafe` marker). Missing any
  # of these makes the file un-collectable and silently cancels repro_test to
  # False on both trees — a grader artifact (cost opus a spurious 0.80 -> 1.00).
  pip install --quiet \
    "pydantic-core==2.47.0" "typing-extensions>=4.15.0" "annotated-types>=0.6.0" \
    "typing-inspection>=0.4.2" \
    pytest pytest-mock "pytest-run-parallel>=0.3.1" pytest-benchmark \
    jsonschema dirty-equals cloudpickle "email-validator>=2.0.0" faker
  deactivate
  echo "gradevenv ready ($GRADEVENV)"
fi
echo "done."
