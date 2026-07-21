# Changelog — airflow-duplicate-task-execution

## v1 (2026-07-10)

The recorder-mirror: built deliberately to the profile that made fable
fail senior-swe-bench's task-run-recorder task (see
experiments/ssb-recorder-rerun and the skill's difficulty-validated
criteria). High-prior repo (airflow) whose post-cutoff v3 architecture
invalidates v2-era model priors; crash-window persistence-timing bug at
the executor/DB boundary (upstream #65594 by ashb, merged 2026-04-23);
symptoms-only ticket (no repro recipe, no config names). Hidden contract
test three-way verified (pre-fix FAILS, oracle passes, hermetic on
sqlite). Grading builds a per-tree uv venv (airflow's editable workspace
makes PYTHONPATH shadowing unreliable). Known caveat recorded in
task.toml: the v1 hidden test asserts the queuing-step postcondition via
the capability flag — an executor-side window-closing fix would need a
grader v2 (skill rule 8 applies).

## Calibration + v1 grader limitation (2026-07-11)

- **fable 0.90** (behavioral 1.00): canonical fix — pre-assign
  external_executor_id at queue time (same 7 files as upstream #65594).
- **opus 0.50 — GRADER ARTIFACT, not a failure.** Opus produced a valid
  ALTERNATIVE fix (skip resetting an un-adoptable task that still emits
  heartbeats — resetting a live task is what double-runs it; genuinely-dead
  orphans with stale heartbeats still reset). Coherent, behaviorally
  motivated, shipped with a real regression test asserting num_reset_tis==0
  for the alive-unadoptable case. Failed f2p_contract ONLY because the v1
  hidden test asserts the CANONICAL queuing-step postcondition (id persisted
  in the queuing UPDATE), which opus's reset-path fix never touches. This is
  exactly the caveat task.toml flagged — and shipping v1 anyway was the
  mistake (the flag should have blocked calibration until v2).

**Conclusion: BOTH tiers effectively solve the airflow bug** (fable via
queue-time pre-assign, opus via heartbeat-based reset protection) — two
DIFFERENT valid fixes, both in the adoption/reset subsystem the symptom
points at. The recorder-mirror did not gate either tier; cause-layer
displacement (symptom adjacent to fix) is confirmed, now doubly.

**v2 grader needed (mechanism-agnostic):** an integration-level behavioral
test — after a queue-window crash the running task is NOT re-dispatched
(no duplicate) AND genuinely-dead orphans ARE reset. Both fixes pass it;
neither the canonical nor the heartbeat mechanism is privileged. Until v2,
this task's opus score is not a valid capability datapoint.
