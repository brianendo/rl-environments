# Changelog — prefect-orchestration-degradation (multi-cause composite)

## v0 (2026-07-12) — FOUNDATION (verified pieces; not yet a runnable task)

Started the fresh multi-cause composite — the one lever that has reliably gated
opus (celery-reconnect-degradation → 0.75), since the session's five single-bug
tasks showed opus solves single real-repo bugs (only pandera #2354 gated).

**Verified this session:**
- **3-cause set locked** (independent, post-cutoff, host-buildable) — see
  task.toml [causes]: A #22451 (events feed goes dark), B #22316 (duplicate Late
  bursts, an independent-omission), C #22456 (deploy-day runs skipped — the HIGH-
  displacement opus-misses cause with a built-in decoy).
- **Base commit chosen**: parent of B's merge `00b6dc3c` — the newest commit where
  all three bugs are present. prefect 3.7.6.dev1 installs + runs on host arm64
  (`arch -arm64 python3.11 -m venv`), so this is a HOST task (no Docker).
- **Umbrella ticket drafted** (task.toml [umbrella_ticket]): one "server unreliable,
  quiet-failing" report whose three sub-symptoms point at three unrelated sites.
- **Cause C contract VERIFIED** (`hidden/test_cause_C_rrule_anchor.py`): at the
  base the deploy-day run hours come back [13,14,15,16,6,7] (morning runs skipped)
  and must be [8,9,10,11,12,13] fixed. Mechanism-agnostic (asserts run times).

**Remaining to make it runnable (a focused build):**
1. Contract test for **A** (in-process fake websocket that disconnects after an
   unconfirmed event; assert the checkpoint loop reconnects + resends + confirms).
2. Contract test for **B** (server test harness on in-memory sqlite; assert an
   already-Late run produces no additional Late transition / no duplicate enqueue
   — graded as ONE checkpoint, both halves required, to avoid over-gating).
3. `make_world.sh` (clone prefect @ base, scrub, arm64 venv), `grade.py`
   (per-cause checkpoints, host arm64), `task.md` from the umbrella symptom.
4. Verify all three contracts FAIL on the buggy base; second-valid-fix QA.
5. Local opus calibration (host arm64, subscription) — the payoff: does bundling
   make opus drop C while clearing A and B?

**Why banked, not rushed:** three robust mechanism-agnostic hermetic contract
tests for prefect internals (websocket transport, server orchestration harness,
deployment-path normalizer) is a multi-hour build; rushing it risks a fragile
grader. The hard, uncertain piece (the gating cause C) is verified end-to-end,
and everything needed to finish is captured here + in task.toml.

## v1 calibration — VOID (CONTAMINATED, 2026-07-12)

First local opus run on the A+C composite = **contaminated, discarded.** The
audit caught opus running `curl raw.githubusercontent.com/PrefectHQ/prefect/main`
and then DIFFING the buggy tree against upstream main — the transcript shows it
reading out the exact cause-C `validators.py` fix and copying it. Result (C pass,
A fail) is fetch-aggression, not capability. VOID.

**Confirmed finding (docs/09):** contamination is TASK-DIFFICULTY-DEPENDENT.
Every earlier opus run this session audited clean (opus solved from local source);
on this harder composite it reached for the internet. So the host-run-with-audit
approach catches contamination but wastes the run — hard tasks REQUIRE real
network isolation to calibrate. Docker --network none needs API credits (out);
the host fix is to block github via /etc/hosts during the run (keeps the
Anthropic API up). Re-run pending isolation.
