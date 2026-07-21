# Changelog — prefect-recorder-flush-death

## v1 (2026-07-12) — initial build (CONTAINER-NATIVE)

Real-repo task from **PrefectHQ/prefect PR #22441** (issue #21057), merged
2026-07-06 (post-cutoff), core maintainer. **The strongest difficulty pick of
the 2026-07 harvest** — the recorder-family phenotype that gated fable in the SSB
experiments, chosen for three compounding levers: non-greppable emergent symptom
("task runs randomly missing from the DB"), a decoy cause ("why is an event
dropped?"), and layer displacement (symptom at the DB write path, fix in the
service's periodic-flush exception handling).

**The bug.** `TaskRunRecorder.flush_periodically()` wrapped `while True` inside
`try/except CancelledError`; when `flush()` re-raises on a dropped event, the
exception escapes the loop and the never-awaited periodic task dies SILENTLY —
every later task-run event is stranded until the server restarts.

**CONTAINER-NATIVE — a new task architecture.** The host Mac can't run prefect
(compiled deps — asyncpg, pydantic-core — hit x86_64/arm64 mismatches under the
universal2 python3.11). So the world is a **Docker image** (`environment/
Dockerfile`, built by `scripts/build_image.sh`), and grading runs **in-container**:
`grade.py` mounts the agent's `src/prefect` over the image's editable install,
injects the hidden contract, and runs pytest there — with `--network none`, which
also closes the upstream-fetch leak. First task where the host gradevenv model
doesn't apply.

**Verified.** In-container f2p confirmed: the hidden contract
(`hidden/test_flush_survives_drops.py`, a self-contained `--noconftest` test that
drives the recorder consumer and monkeypatches the DB write) FAILS on the pre-fix
tree (the loop dies, the good event is stranded) and PASSES with the fix.
Container-native grade.py validated end-to-end: **noop 0.00 / oracle 1.00**.

**Grader.** Contract-coupled (observable: after a persist failure drops one
event, a later event is still recorded), never the oracle's try/except shape.
The oracle PR was AI-authored (Co-authored-by: Claude Fable 5) — extra reason to
grade behavior, not mechanism.

### Remaining polish (not blocking)
- grade.py v1 is **f2p_contract-only** (weight 1.0). Add `repro_test` (agent's
  regression test fails on the pre-fix tree, in-container) and `no_regression`
  (normal recording still works) — the task.toml weights (0.60/0.25/0.15) are the
  intended target.
- A `run_agent_docker.sh` that drives the agent inside the image (needs
  ANTHROPIC_API_KEY for headless in-container auth) and grades in-container.
- Calibration: opus/fable — the frontier probe this task was built for. Pending.
