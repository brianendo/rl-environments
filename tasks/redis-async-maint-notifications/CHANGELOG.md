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

**QA gradient** (qa/qa.py): baseline / oracle (#4177 + its test file) 1.00 /
second (#4114 scoped patch + its own test file) 1.00 / hack-sticky
(completion-state restore broken) must fail timeout_relaxation.
