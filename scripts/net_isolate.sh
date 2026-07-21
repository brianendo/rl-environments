#!/usr/bin/env bash
# Host network isolation for calibration runs — PREVENTION layer. Blocks the
# upstream-fetch hosts (GitHub) at /etc/hosts so a host `claude` run cannot pull
# the oracle, while leaving the Anthropic API reachable so the agent still works.
# Pairs with the automatic DETECTION gate (grading/judge_run.py voids any run
# whose transcript shows a fetch).
#
#   sudo scripts/net_isolate.sh on     # block GitHub (before a calibration)
#   sudo scripts/net_isolate.sh off    # restore (after)
#   scripts/net_isolate.sh status
#
# On macOS this needs sudo (edits /etc/hosts). Entries are fenced by a marker so
# `off` removes exactly what `on` added.
set -euo pipefail

HOSTS=/etc/hosts
MARK="# rl-environments net_isolate"
LEAK_HOSTS=(github.com raw.githubusercontent.com codeload.github.com
            api.github.com objects.githubusercontent.com gist.githubusercontent.com)

case "${1:-status}" in
  on)
    if grep -q "$MARK" "$HOSTS"; then echo "already isolated"; exit 0; fi
    { echo "$MARK (begin)"; for h in "${LEAK_HOSTS[@]}"; do echo "0.0.0.0 $h"; done; echo "$MARK (end)"; } >> "$HOSTS"
    echo "GitHub blocked. Run calibrations now; the Anthropic API is unaffected."
    ;;
  off)
    if ! grep -q "$MARK" "$HOSTS"; then echo "not isolated"; exit 0; fi
    # delete the fenced block
    sed -i '' "/$MARK (begin)/,/$MARK (end)/d" "$HOSTS" 2>/dev/null || \
      sed -i "/$MARK (begin)/,/$MARK (end)/d" "$HOSTS"
    echo "restored."
    ;;
  status)
    if grep -q "$MARK" "$HOSTS"; then echo "ISOLATED (GitHub blocked)"; else echo "not isolated"; fi
    ;;
  *) echo "usage: sudo $0 {on|off|status}" >&2; exit 2 ;;
esac
