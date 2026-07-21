# redis-async-maint-notifications — task changelog

## v1 — 2026-07-20 — initial build

Third real-repo task for the delegation lane, built to hit the FULL
precondition set of the sharpened delegation-economics law (sidekick-harness
FINDINGS §2): **deep + discovery-heavy + ADDITIVE (parallel implementation
beside a sync twin — pandera's exact shape) + contract-briefable**. This is
the delegation-WINS probe after quarter-close (spec-transfer depth → solo)
and anyio (invasive unit → no hand-off) both landed solo-side.

**Provenance**: redis-py, maintainer petyaslavova. Original PR #4114
(standalone async port) superseded by landed PR #4177 (standalone + cluster
+ scenario-test migration), merge `6933f60`, 2026-07-13 (post-cutoff); world
at parent `10295593`. NOTE: #4114's GH mergeCommit oid does not exist in
history — the supersede was discovered because `git cat-file` failed on it.

**Scope**: standalone async client only. The async-CLUSTER test file fails
7 + errors 6 EVEN AT THE MERGE COMMIT in this environment — cluster is out
of ticket and grader scope. Scenario tests (live fault-injection infra) are
explicitly out of scope in the ticket.

**f2p gate**: landed async standalone test file: collection error at parent
(redis.asyncio.maint_notifications doesn't exist) → 58/58 pass at merge.
Sync twin suites hermetic and green at both (44 + 100 tests, no server).

**Hidden suite — wire-level, the shape-agnosticism finding of this build**:
upstream's own async tests could NOT serve as graders: they import
#4177-only class names (`AsyncOSSMaintNotificationsHandler` — absent from
the #4114 tree) and test handler protocols against a `DummyAsyncConnection`
that *implements the oracle's internal interface*. Instead the hidden suite
drives the REAL client/parser stack through a scripted RESP3 server behind
a patched `asyncio.open_connection` (response scripting ported from the
sync suite's MockSocket — protocol, not mechanism; real `StreamReader` fed
by a fake writer). Assertions = the sync twin's public maintenance surface
(ticket pins parity: `maintenance_state`, relaxed/restored socket timeouts,
temporary endpoint adoption) + wire observables (bytes sent, connect
targets). One mechanism-detail assertion was removed during oracle
validation (`should_reconnect()` on the *receiving* connection — the
reconnect-target contract is carried by the wire-level test instead).

**Dual-oracle second-valid gate (strongest form yet)**: the hidden suite
passes 10/10 on BOTH the landed #4177 implementation AND the pre-review
#4114 head — two implementations that differ in class naming, pool
locking/close mechanics, and IP-resolution flow — and fails 9/10 at the
parent (the 1 pass is the RESP2 back-compat regression test, by design).
The #4114 tree thereby serves as the deliberately-different second valid
implementation without hand-authoring one.

**QA gradient** (qa/qa.py): baseline 0.30 / oracle (#4177 + its test file)
1.00 / second (#4114 scoped patch + its own test file) 1.00 / hack-sticky
(completion-state restore broken) fails timeout_relaxation (0.75).

## Calibration — 2026-07-20 (n=1 each, contamination-audited clean)

- `fable+sonnet@cc-fanout`: **0.90**, $17.90 notional, 20.6 min,
  **2 delegations briefed in adjacent messages** (~turn 70/71: one sidekick
  implements the port, one writes the hermetic tests *in parallel*),
  **1 lead edit**. Sidekick carried the work: 127k output tokens vs the
  lead's 45k. Failed checkpoint = self_consistent only, verified fair by
  rebuilding the tree from the archived diff: 2/43 of the test-sidekick's
  own tests fail against the impl-sidekick's pool-edge behavior
  (integration drift between the parallel workstreams). All hidden
  CONTRACT checkpoints pass.
- `fable-solo@cc`: **1.00**, $53.57, 34.8 min, 32 edits, 0 delegations.
  Cost driver: **42M cache-read tokens ($42.06)** — the solo lead
  accumulated and re-read the entire port context at fable rates.

**Design-intent verdict: the delegation-wins prediction HELD, prospectively
and at the largest margin measured (−67%, plus 1.7× wall-clock).** This
task was built to the sharpened law's full precondition set with the
prediction registered in task.toml before any run. See sidekick-harness
FINDINGS §2 (law confirmation + token decomposition) and §1 (the new
parallel impl/tests fan-out mode and its drift cost).
