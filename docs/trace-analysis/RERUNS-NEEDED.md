# Network-isolated re-runs needed (opened 2026-07-11)

The trace pass (`real-repo-single-cluster.md`, `composite-and-controls-cluster.md`)
found that several real-repo calibration scores are **oracle-contaminated via
live upstream fetch** — the agent `curl`ed `raw.githubusercontent.com/<repo>/main`
or `git clone`d the repo and ported the post-cutoff fix. `rm -rf .git` does
nothing against a network fetch; for a post-cutoff bug, upstream HEAD *is* the
oracle. Those scores measure fetch-aggression, not capability, so the difficulty
lever is unmeasurable on them.

**Re-run these NETWORK-ISOLATED (`docker run --network none`, or host offline),
auditing each transcript for `curl`/`wget`/`git clone`/`git fetch`/`pip install
<repo>` of the target project. Exclude any contaminated run.**

| Task | Run to redo | Original score | Why suspect |
|---|---|---|---|
| celery-worker-stall-after-reconnect | fable v1 (1.0) | 1.00 | fetch-suspected; opus 0.5 looked like a grader/placement artifact — re-sim passed. Re-run BOTH isolated. |
| airflow-duplicate-task-execution | fable v1 (0.9) | 0.90 | transcript `curl`ed `.../apache/airflow/main/...` and ported fix+tests. opus 0.5 was the one CLEAN (non-fetching) run → the only real displacement signal here. |
| anyio-lock-cancellation-deadlock | fable v1 (1.0) + opus v1 (1.0) | 1.00/1.00 | fable `git clone`d + diffed anyio. Re-run both isolated. |
| celery-reconnect-degradation (composite) | fable v1 (0.9) | 0.90 | fable escaped displacement by diffing against upstream `main` rather than reasoning from symptoms. opus 0.75 was clean (the sharp displacement signal). Re-run fable isolated. |
| redis-cache-invalidation-hang | (v1 scores already known grader artifacts) | 0.55/0.45 | Not fetch — grader-coupling; clean under v2/v3. No re-run for leak; noted for completeness. |

**Clean (non-fetching) signals to preserve as the trustworthy baseline:**
- opus/airflow 0.5 — genuine cause-layer-displacement miss.
- opus/pandera 0.45 — greppable-bypass + two-sided-completeness.
- opus/composite 0.75 — missed exactly the highest-displacement cause.

**Blocked on:** fable credits (Fable 5 limit hit 2026-07-11) + a network-isolated
run path. `scripts/run_agent_docker.sh` + `docker build --network none` at grade
time is the intended vehicle; the host `run_agent.sh` cannot enforce isolation.

**Also pending (separate):** fable calibration of `pandera-drop-invalid-rows-
serialization` v1 (never ran — credit limit).
