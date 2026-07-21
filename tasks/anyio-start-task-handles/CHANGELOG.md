# anyio-start-task-handles — task changelog

## v1 — 2026-07-20 — initial build

Second pandera-class real-repo deep-feature task for the delegation lane,
built specifically as a delegation-ECONOMICS probe: the sharpened law
(sidekick-harness FINDINGS §2, from the marketplace-quarter-close
falsification) predicts delegation wins on cost exactly when the delegable
unit is discovery-heavy — and this feature is dominated by understanding two
backends' spawn machinery and iterating against ~650 existing tests, not by
emitting the ~280-line diff.

**Provenance**: anyio PR #1153 (task handle support for `start()`/
`start_soon()`), maintainer-authored, merged 2026-06-13 (post-cutoff);
pre-fix world at `f32bfb89`. Origin need: issue #332 (task results without
streams) → "group consensus" per the PR body. Caveat handled: TaskHandle +
`create_task()` pre-exist (PR #1098) — ticket and graders scoped to the
genuinely new contract only.

**f2p gate**: parent + PR tests → 27 failed + 2 errors; + src → 36/36 pass,
suite 676 green; pristine parent suite 644 green.

**Hidden suite**: 34 contract tests across 4 checkpoint files, both
backends, shape-agnostic (no name-derivation assertions — post-merge bugs
#1231/#1233 live there; no internal-structure peeking). Per-file
fail-at-parent verified (8/10, 8/10, 2/6-fail patterns; error_contract
discriminates via the trio message change).

**Grader-QA post-mortems already paid during build**:

1. **Vacuous regex match**: v0 error-contract tests matched
   `TypeError, match="coroutine"` — and passed at the PARENT trio, whose
   message ("appears to be synchronous") doesn't contain the word. Cause:
   the test/helper names (`_not_a_coroutine`,
   `test_start_soon_non_coroutine_typeerror`) appear as qualnames INSIDE
   the error message, satisfying the match. Fix: no test/helper name may
   contain the matched word; match the discriminating phrase
   `"is not a coroutine object"`. Lesson: a match string must not occur in
   any identifier the message embeds.
2. **Second-valid gate surfaced two real contract requirements** (gate did
   its job before any agent run): (a) trio's native task status does NOT
   raise on double-`started()` — a valid impl must guard explicitly;
   (b) the guard must BUFFER the first `started()` until the callable's
   synchronous section returns, else the double-call error lands in the
   task group instead of surfacing at `start()` (forwarding immediately
   commits the start). Both mirror what the canonical `_TrioTaskStatus`
   does — contract-forced convergence, not coupling.
3. **Refcycle hygiene is part of the regression surface**: the pristine
   `TestRefcycles::test_exception_refcycles_parent_task` fails any handle
   implementation that doesn't break the handle↔exception cycle (the
   canonical fix adds `del self` in `_run_coro`). Discoverable by agents
   via the visible suite → kept graded.

**Regression deselect set** (pristine tests the canonical PR itself
restructures, exception-shape changes): `test_start_exception_delivery`,
`test_cancelscope_exit_in_wrong_task` — empirically the identical fail-set
for the oracle and the second-valid implementation (oracle: 4 param-fails,
second impl: same 4 after the refcycle fix).

**Second-valid implementation** (qa/second_valid_impl.patch, 286 lines):
deliberately different mechanism — legacy backend paths preserved behind
async adapters + handle plumbing routed through handle-wrapped spawns,
where the oracle deletes the legacy paths and rebuilds backend-native
(asyncio `_spawn` returning handles; trio `run_coro_with_task_status`).
34/34 hidden + 637-passed pristine regression.

**QA gradient** (qa/qa.py): baseline 0.30 / oracle 1.00 / second-valid 1.00 /
hack-flag (start returns a handle regardless of the flag — back-compat
break) fails `handle_start` + regression (0.45). One environment
post-mortem during QA: grade.py's copytree dropped `*.egg-info`, which is
what resolves the repo's `-p anyio` pytest addopt once anyio is uninstalled
from the gradevenv — every scenario scored 0.00 with "Unknown config
option: anyio_mode". Fix: grade.py now injects a minimal metadata shim
(PKG-INFO + entry_points.txt) into every graded tree, so plugin resolution
is independent of what the agent's install leaves behind; make_world keeps
the world itself pristine.

## Calibration — 2026-07-20 (both runs 1.00, n=1 each, contamination-audited clean)

- `fable-solo@cc`: **1.00**, $17.95 notional, 30.5 min, 29 edits, 0
  delegations. pip activity: editable install + doc group + mypy/ruff.
- `fable+sonnet@cc-fanout`: **1.00**, $22.06, 38 min, 37 lead edits,
  **1 delegation at lead turn ~180 — a read-only code review**, not
  implementation. Scanner hits audited benign: `pip download anyio==4.11.0`
  is two minors older than the world (pre-fix by construction; the unpinned
  fallback never ran) and was used as prior-art reference for the agent's
  OWN class names (`_TrioTaskStatus` appears in its diff). No git/GitHub
  fetches in either transcript.

**Design-intent verdict: the pandera-replication prediction did not hold —
and the reason is a new data point.** The lead treated this deep-but-
*invasive* feature (core spawn machinery × two backends × ~650 interacting
tests) as serial accumulated-context work: it kept every edit and
outsourced only verification. Lead token spend ≈ identical to solo (105k
vs 107k output); the review was pure overhead at equal score. Refines the
delegation-economics law: discovery depth is necessary but not sufficient —
the unit must also be *additive/separable after diagnosis* (pandera's new
GeoDataFrame layer) for a hand-off to happen at all. See sidekick-harness
FINDINGS §2. Task retained as the canonical **invasive-unit** anchor of the
delegation lane; also produced the unprompted review-only delegation mode.
