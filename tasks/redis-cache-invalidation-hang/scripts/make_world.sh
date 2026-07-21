#!/usr/bin/env bash
# Build the task world: redis-py at the pre-fix commit, history scrubbed.
#
# The world is NOT committed to this repo (see .gitignore) — it is a real
# OSS checkout, reproducibly rebuilt from the pinned commit. Anti-leak: the
# entire .git history is removed and re-initialized as a single baseline
# commit, so the upstream fix (merged 2026-04-02, PR #4014) is unreachable.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORLD="$TASK_DIR/world"

# scrub enforcement (runs before any early-exit): a pre-existing world must
# have no git history — agents git-show old commits to find the fix.
if [ -d "$WORLD" ] && [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf \"$WORLD\" and rebuild." >&2
  exit 1
fi
PRE_FIX_COMMIT="e054f089652b59bcbff44508a7286501bb0612a9"

if [ -d "$WORLD" ]; then
  echo "world already exists: $WORLD"
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git clone --quiet https://github.com/redis/redis-py "$TMP/redis-py"
git -C "$TMP/redis-py" reset --hard --quiet "$PRE_FIX_COMMIT"
rm -rf "$TMP/redis-py/.git"

mv "$TMP/redis-py" "$WORLD"
echo "world built at $WORLD (redis-py @ ${PRE_FIX_COMMIT:0:12}, history scrubbed)"

# --- scrub enforcement (do not remove) ------------------------------------
# The world MUST have no git history: agents actively `git show` old commits
# to find the fix/verifier (opus did exactly this, 2026-07-10). Fail loud
# rather than ever run against an unscrubbed tree.
if [ -e "$WORLD/.git" ]; then
  echo "FATAL: $WORLD/.git exists — history not scrubbed. rm -rf it." >&2
  exit 1
fi
