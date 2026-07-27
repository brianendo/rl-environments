#!/usr/bin/env bash
# Run a coding agent against the task in a sandbox copy, grade it, and
# archive the full run under runs/<timestamp>-v<version>-<model>/:
#   transcript.jsonl  — full agent trajectory (every message + tool call)
#   diff.patch        — what the agent changed vs the baseline world
#   grade.json        — verifier report
#   meta.json         — model, timing, exit code, sandbox path
#
# Usage: ./run_agent.sh [model] [count]   e.g. ./run_agent.sh fable 1
#        ./run_agent.sh --manual          create the sandbox and print instructions only
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GRADE_PY="$TASK_DIR/gradevenv/bin/python"   # deps-only venv (see make_world.sh)

COUNT="${2:-1}"
if [[ "$COUNT" -gt 1 ]]; then
  for i in $(seq 1 "$COUNT"); do
    echo "########## run $i of $COUNT ##########"
    "$0" "${1:-opus}"
  done
  echo
  python3 "$TASK_DIR/summarize.py"
  exit 0
fi

[ -d "$TASK_DIR/world" ] || bash "$TASK_DIR/scripts/make_world.sh"

RUN_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ppco-task-run-XXXXXX")"

if [ -e "$TASK_DIR/world/.git" ]; then
  echo "FATAL: world/.git exists — history not scrubbed; refusing to sandbox it." >&2
  exit 1
fi

cp -R "$TASK_DIR/world/." "$RUN_DIR/"
git -C "$RUN_DIR" init -q
# Bytecode and test caches are copied in from world/ and regenerate the moment
# the agent runs the suite, which otherwise lands in every baseline and diff.
# Excluded via .git/info/exclude rather than a .gitignore in the world so the
# agent's view of the repo is unchanged.
printf '__pycache__/\n*.py[cod]\n.pytest_cache/\n' > "$RUN_DIR/.git/info/exclude"
git -C "$RUN_DIR" add -A
git -C "$RUN_DIR" commit -qm "baseline"
BASELINE_SHA="$(git -C "$RUN_DIR" rev-parse HEAD)"

echo "sandbox: $RUN_DIR"

if [[ "${1:-}" == "--manual" ]]; then
  echo
  echo "Run your agent in the sandbox with the prompt from:"
  echo "  $TASK_DIR/task.md"
  echo "Then grade with:"
  echo "  $GRADE_PY $TASK_DIR/grade.py --solution $RUN_DIR"
  exit 0
fi

MODEL="${1:-opus}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TASK_VERSION="$(cat "$TASK_DIR/VERSION" 2>/dev/null || echo 0)"
GIT_SHA="$(git -C "$TASK_DIR" rev-parse --short HEAD 2>/dev/null || echo none)"
GIT_DIRTY="$(git -C "$TASK_DIR" status --porcelain -- "$TASK_DIR" 2>/dev/null | grep -q . && echo true || echo false)"
OUT_DIR="$TASK_DIR/runs/${STAMP}-v${TASK_VERSION}-${MODEL}"
# STAMP is second-granularity; back-to-back runs of the same model in a loop
# would otherwise silently overwrite each other's record.
if [[ -e "$OUT_DIR" ]]; then
  SUFFIX=2
  while [[ -e "${OUT_DIR}-${SUFFIX}" ]]; do SUFFIX=$((SUFFIX + 1)); done
  OUT_DIR="${OUT_DIR}-${SUFFIX}"
fi
mkdir -p "$OUT_DIR"
echo "archiving to: $OUT_DIR"

START="$(date +%s)"
set +e
(cd "$RUN_DIR" && claude -p "$(cat "$TASK_DIR/task.md")" \
  --model "$MODEL" \
  --permission-mode acceptEdits \
  --output-format stream-json --verbose) > "$OUT_DIR/transcript.jsonl" 2> "$OUT_DIR/agent-stderr.log"
AGENT_EXIT=$?
set -e
DURATION=$(( $(date +%s) - START ))

python3 - "$OUT_DIR/transcript.jsonl" <<'EOF' || true
import json, sys
result = {}
for line in open(sys.argv[1]):
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        continue
    if obj.get("type") == "result":
        result = obj
print("=== agent final message ===")
print((result.get("result") or "(no result message)")[:2000])
print(f"\nturns={result.get('num_turns')} cost_usd={result.get('total_cost_usd')}")
EOF

echo
echo "=== agent diff ==="
git -C "$RUN_DIR" add -A
git -C "$RUN_DIR" -c core.hooksPath=/dev/null commit -qm "agent changes" --no-verify 2>/dev/null || true
git -C "$RUN_DIR" diff "$BASELINE_SHA" HEAD > "$OUT_DIR/diff.patch"

# Record-consistency gate. A run whose transcript shows file edits but whose
# diff carries no source change is not reproducible and must not be trusted or
# mined later -- the score may still be right, but the artifact does not
# support it. Seen once (stale-screen-cache 20260710T012025Z-v1-fable: score
# 1.0, diff contained only .pyc). Root cause never reproduced, so this detects
# rather than prevents.
if ! git -C "$RUN_DIR" diff --name-only "$BASELINE_SHA" HEAD | grep -qv -e '__pycache__' -e '\.py[cod]$'; then
  if grep -qE '"(str_replace|create|edit)"|Edit|Write' "$OUT_DIR/transcript.jsonl" 2>/dev/null; then
    echo "RECORD INCONSISTENT: transcript shows edits but diff has no source change" \
      | tee "$OUT_DIR/RECORD_INVALID"
  fi
fi
git -C "$RUN_DIR" diff "$BASELINE_SHA" HEAD --stat

echo
echo "=== grading ==="
"$GRADE_PY" "$TASK_DIR/grade.py" --solution "$RUN_DIR" --out "$OUT_DIR/grade.json"

# AUTOMATIC contamination gate: void the run if the agent fetched upstream. Fails
# loud (exit 3) so a contaminated score is never silently trusted. (Prevention:
# run under `sudo scripts/net_isolate.sh on`.)
echo
echo "=== contamination audit ==="
python3 "$TASK_DIR/../../grading/judge_run.py" "$OUT_DIR" || \
  echo "!!! this run is CONTAMINATED — grade.json marked score_void; discard it."

cat > "$OUT_DIR/meta.json" <<EOF
{
  "task": "pandera-parser-coercion-order",
  "task_version": $TASK_VERSION,
  "task_commit": "$GIT_SHA",
  "task_tree_dirty": $GIT_DIRTY,
  "model": "$MODEL",
  "started_utc": "$STAMP",
  "duration_seconds": $DURATION,
  "agent_exit_code": $AGENT_EXIT,
  "sandbox": "$RUN_DIR"
}
EOF

echo
echo "run archived: $OUT_DIR"
