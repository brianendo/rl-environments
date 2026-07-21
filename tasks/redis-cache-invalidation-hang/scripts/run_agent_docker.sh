#!/usr/bin/env bash
# Reference: run the agent in TRUE ISOLATION via the task's Docker image, then
# grade on the host. This is the strong path (publish / adversarial / untrusted
# model) — the container gives the agent a filesystem with ONLY the scrubbed
# world: no hidden/ tests, no grade.py, and no reachable fix in git history
# (verified — see environment/Dockerfile). The local run_agent.sh is the fast
# path for trusted-model calibration.
#
# Isolation properties proven on this image (2026-07-10):
#   - hidden tests + grade.py never enter the image (they live task-side, host)
#   - `git show <fix-sha>` fails in-container (rm -rf .git + fresh baseline)
#
# THE ONE UNSOLVED PIECE: running the agent CLI inside the container needs
# headless auth. Subscription auth does not work headless; set ANTHROPIC_API_KEY
# (billed to API credits) to enable the in-container agent step. Without it,
# this script builds + proves isolation + grades a solution you pass in, but
# cannot itself drive the agent. That gap is why local calibration uses the
# host path with the 4 scrub guards + transcript audit instead.
set -euo pipefail

TASK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="rl-$(basename "$TASK_DIR"):latest"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="$TASK_DIR/runs/${STAMP}-docker-${1:-opus}"

echo "building image $IMAGE ..."
docker build -q -t "$IMAGE" "$TASK_DIR/environment/" >/dev/null

# Isolation self-check — refuse to proceed if the image leaks anything.
LEAK=$(docker run --rm "$IMAGE" sh -c '
  test -e /repo/*/hidden* && echo hidden;
  find /repo -name grade.py | grep -q . && echo grader;
  git -C /repo/* log --all --oneline 2>/dev/null | wc -l')
if echo "$LEAK" | grep -qE "hidden|grader"; then
  echo "FATAL: image leaks hidden tests or grader — check the Dockerfile" >&2
  exit 1
fi

CID=$(docker run -d "$IMAGE" sleep infinity)
trap 'docker rm -f "$CID" >/dev/null 2>&1' EXIT

if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
  echo "running agent in-container (API auth) ..."
  docker exec -e ANTHROPIC_API_KEY -w /repo "$CID" sh -c '
    command -v claude >/dev/null || npm i -g @anthropic-ai/claude-code >/dev/null 2>&1
    cd "$(ls -d /repo/*/)" && claude -p "$(cat /dev/stdin)" --model '"${1:-opus}"' \
      --permission-mode acceptEdits --output-format stream-json --verbose' \
    < "$TASK_DIR/task.md" > "$OUT_DIR/transcript.jsonl" 2>&1 || true
else
  echo "no ANTHROPIC_API_KEY — skipping the in-container agent step."
  echo "isolation is proven; pass a solved tree to grade.py to grade on the host."
fi

# Extract the (possibly agent-modified) world to the host and grade there —
# hidden tests are injected only host-side, never seen by the container.
mkdir -p "$OUT_DIR/solution"
docker cp "$CID:/repo/." "$OUT_DIR/solution/" >/dev/null
SOLUTION_DIR=$(ls -d "$OUT_DIR/solution"/*/ | head -1)
echo "grading $SOLUTION_DIR on the host ..."
python3 "$TASK_DIR/grade.py" --solution "$SOLUTION_DIR" --out "$OUT_DIR/grade.json" || true
echo "artifacts in $OUT_DIR"
