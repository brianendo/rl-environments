#!/usr/bin/env bash
# Build the task world: litestar at the pre-fix commit, history scrubbed.
#
# World gitignored, rebuilt from the pinned commit. Anti-leak: `rm -rf .git`
# (upstream PR #4833, merged 2026-06-06, post-cutoff, must be unreachable).
# litestar's version is STATIC in pyproject.toml, so the scrub is safe.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"
REPO="https://github.com/litestar-org/litestar"
PRE_FIX_COMMIT="7d7eba6cdfded5a3113d383bf8f95440346d1cb9"  # parent of merge a51555af (PR #4833)

if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\"." >&2; exit 1
fi
if [ -d "$WORLD" ]; then echo "world already exists: $WORLD"; exit 0; fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git clone --quiet "$REPO" "$TMP/litestar"
git -C "$TMP/litestar" reset --hard --quiet "$PRE_FIX_COMMIT"
rm -rf "$TMP/litestar/.git"
mv "$TMP/litestar" "$WORLD"
echo "world built at $WORLD (litestar @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"
if [ -e "$WORLD/.git" ]; then echo "FATAL: $WORLD/.git exists." >&2; exit 1; fi

# --- grading venv (deps ONLY — litestar imported from the solution via
# --- PYTHONPATH so the graded code is the agent's). litestar is pure-python;
# --- pydantic is needed because the OpenAPI/schema path imports the pydantic
# --- plugin; httpx powers the TestClient the runtime contract uses. ----------
GRADEVENV="$TASK_DIR/gradevenv"
if [ ! -d "$GRADEVENV" ]; then
  echo "building grading venv (python3.11, deps-only) ..."
  python3.11 -m venv "$GRADEVENV"
  # shellcheck disable=SC1091
  . "$GRADEVENV/bin/activate"
  python -m pip install --quiet --upgrade pip
  pip install --quiet \
    "anyio>=3" "httpx>=0.22" "msgspec>=0.19.0" "multidict>=6.0.2" typing-extensions \
    click "rich>=13.0.0" "rich-click<1.9" "multipart>=1.3.1" "sniffio>=1.3.1" \
    pydantic pytest polyfactory pytest-mock
  # (polyfactory + pytest-mock: the repro checkpoint runs the agent's changed
  # test files with --noconftest; if a test lives in an existing file importing
  # tests.models, polyfactory must be present. litestar's tests/conftest.py chain
  # of optional extras — redis/valkey/cryptography — is intentionally skipped.)
  # litestar reads its own package metadata at import (importlib.metadata) and
  # 3.0.0b0 is not on PyPI — provide minimal dist-info so the world imports from
  # source (grade.py shadows the CODE via PYTHONPATH; only the version comes here).
  SP="$(python -c 'import site;print(site.getsitepackages()[0])')"
  mkdir -p "$SP/litestar-3.0.0b0.dist-info"
  printf 'Metadata-Version: 2.1\nName: litestar\nVersion: 3.0.0b0\n' \
    > "$SP/litestar-3.0.0b0.dist-info/METADATA"
  deactivate
  echo "gradevenv ready ($GRADEVENV)"
fi
echo "done."
