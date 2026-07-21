# Experiment: rerunning senior-swe-bench's prefect task against fable

*2026-07-10. Question: does their >75%-frontier-fail hold against fable?*

## Setup (faithful, disclosed deviations only)

- Their exact base commit (c863006), history scrubbed, their instruction
  verbatim — environment section adapted from container to host + a
  Postgres endpoint note (disposable postgres:16 container on :5433).
- Their oracle QA reproduced on our host BEFORE the run: pristine base
  fails the concurrency test, their oracle.patch → 3/3 pass.
- Verifier hidden from the agent (removed pre-run; transcript audited —
  zero git-history archaeology, no verifier access).

## Result

**Fable PASSED their deterministic verifier 3/3** — 57 turns, $8.95.
It reproduced the race (wrote its own asyncio stress test mid-run, then
cleaned it up), fixed both failure modes with the advisory-lock +
atomic-claim (DELETE + claimed-ids comparison) strategy, and added a
169-line regression test file.

## Interpretation — three hypotheses, not one conclusion

1. **Contamination**: this task's PR merged 2026-01-05, AT the frontier
   training-cutoff edge (most of their set is Feb-May). Fable's fix
   strategy matches the canonical PR exactly. Cannot be excluded.
2. **The frontier moved**: their >75% fail was calibrated against
   Opus 4.8 / GPT-5.5-era agents; fable is a tier above. One solve is
   consistent with the ladder result across our whole gym.
3. **This is one of their solvable tasks**: "all but 8% are solved by at
   least one agent" — individual tasks are hard-but-possible by design.

## To actually settle it

Rerun 2-3 of their April-2026-merged tasks (clearly post-cutoff,
contamination excluded) with the same harness. Candidates with
replicable infra: paperless-ngx-perf-workflow-queries,
prefect-fix-subflow-cancellation, posthog tasks need heavier stacks.

Artifacts: instruction.md (as-run), transcript.jsonl (full trajectory),
diff.patch (agent changes incl. its regression tests).
