# Trace analysis — real-repo single-cause debugging cluster

*Pass date 2026-07-10. Theory under test: docs/09-difficulty-anatomy.md.
Central lever = cause-layer DISPLACEMENT (distance between the subsystem a
symptom implicates and the subsystem the fix lives in). Secondary = two-sided
implied contracts (loud half satisfied, quiet half missed). Refinement under
test = "greppable-bypass": displacement collapses when a named token appears
at BOTH the symptom subsystem and the fix subsystem — the agent greps and
localizes instantly.*

Tasks: redis-cache-invalidation-hang, celery-worker-stall-after-reconnect,
airflow-duplicate-task-execution, anyio-lock-cancellation-deadlock,
pandera-drop-invalid-rows-serialization.

---

## Headline finding (read this first)

**The dominant confound in this cluster is NOT displacement — it is a live
upstream-oracle leak.** Scrubbing local git history (`rm -rf .git`) does
nothing against an agent that `curl`s `raw.githubusercontent.com/<repo>/main/…`
or `git clone`s the public upstream. For a post-cutoff fix, upstream HEAD
*contains the fix*. Every fable "solve" in this cluster (celery 1.0, airflow
0.9, anyio 1.0) was obtained by fetching upstream and porting the oracle —
including, in airflow, porting the upstream tests verbatim. The only two runs
that exhibit the difficulty theory cleanly (opus airflow miss, opus pandera
miss) are runs that did **not** fetch upstream. So the tier "splits" are
largely a fetch-behaviour asymmetry, not a capability gap, and displacement
can only be measured on network-isolated runs.

Per-run upstream-fetch ledger:

| task | fable | opus |
|---|---|---|
| redis | none | none |
| anyio | `git clone` upstream + diff | referenced upstream fix (1 call) |
| celery | diffed current upstream main (HAS fix) | fetched **5.5.3** (NO fix) → misled |
| airflow | `curl` upstream main, ported fix+tests | none (worked legit) → **missed** |
| pandera | (aborted, credit limit) | none (grepped locally) → **missed** |

---

## Per-run phenotypes

### redis-cache-invalidation-hang — opus 0.55→**1.0** (v3), fable 0.45→**0.9** (v2)
- **investigation_path:** connection.py → `CacheProxyConnection.send_command`
  → drain/invalidation path. Direct.
- **anchor:** right place first. Symptom ("RESP3 cached read hangs") names the
  cache-proxy subsystem; the fix (`if self._cache.get(key): return` after the
  drain) lives in that same subsystem.
- **lever_operated:** [clean-solve] + [grader-artifact]. The v1 grades cited in
  the tasking (opus 0.55 / fable 0.45) are stale: under corrected v2/v3 graders
  opus=1.0, fable=0.9 (fable lost only the tamper flag). No difficulty signal
  here — it was a mis-weighted `fail2pass` checkpoint.
- **displacement:** LOW; symptom subsystem == fix subsystem. Did not bite.
- **loud_vs_quiet:** single-sided; both halves satisfied.
- **seed_potential:** move the fix off the drained-cache path (e.g. hang
  actually caused by push-handler registration two layers up) to create real
  displacement.

### anyio-lock-cancellation-deadlock — opus 1.0, fable 1.0 (control)
- **investigation_path:** asyncio backend `_asyncio.py` → `Lock.release()` /
  `Semaphore.release()`. Fable first `git clone`d upstream and diffed to isolate
  the planted change; opus reasoned to the same site and cross-checked upstream
  scope.
- **anchor:** right place first (both). Symptom "cancelled waiter strands a live
  waiter" names the primitive's release path; fix prunes cancelled waiters in
  that release path.
- **lever_operated:** [clean-solve], fable also [grader-would-be-artifact-via-
  upstream-fetch].
- **displacement:** LOW; symptom subsystem == fix subsystem. Never bit. The
  red-herring (trio backend next door) did not distract either model.
- **loud_vs_quiet:** single-sided; satisfied.
- **seed_potential:** as-is this is a control confirming low-displacement =
  easy. Network isolation would still leave it easy → good negative control.

### celery-worker-stall-after-reconnect — fable **1.0**, opus **0.5** (SPLIT)
- **investigation_path (opus):** exemplary. disable_prefetch gate → kombu QoS →
  LaxBoundedSemaphore → pool write path → **found `AsynPool.flush()` line 1083
  `self._busy_workers.clear()`** and the FAIR-scheduler mechanism, with a live
  redis repro (`CLIENT KILL`). Localization was perfect and the diagnosis
  correct. Opus fetched upstream **5.5.3**, which lacks the fix, and was briefly
  misled ("genuine long-standing bug, not injected") before reasoning to the
  site anyway.
- **investigation_path (fable):** diffed the whole file against **current**
  upstream (which has the fix), confirmed `flush()` as the only change, ported it.
- **anchor:** BOTH anchored at the exact fix line. Displacement did **not**
  operate.
- **lever_operated:** opus [plausible-wrong-mechanism / probable grader-artifact];
  fable [upstream-fetch bypass].
- **why opus missed (characterized):** opus preserved busy workers via
  `_scheduled_for` + inverting `_fileno_to_inq`; fable used `job._write_to or
  job._scheduled_for` then `proc.inqW_fd`. The hidden test sets `_write_to` and
  `_scheduled_for` to the *same* proc and registers it in `_fileno_to_inq`
  precisely to accept both resolution styles. **I re-simulated opus's exact
  committed logic against the hidden fixture in isolation — it PASSES all three
  assertions.** Combined with opus's `repro_test` and `self_consistent` both
  passing, the recorded f2p failure is **not** explained by displacement or by
  an obvious logic error; it looks like a fix-placement / grader-environment
  artifact (consistent with the memory note that in the sibling *composite*
  celery task opus got this same cause A correct). **Flag for rerun; do not
  count as a displacement miss.**
- **displacement:** BYPASSED (both localized). LOW effective.
- **loud_vs_quiet:** single-cause; opus satisfied the behavioral repro, tripped
  only the oracle-field-coupled hidden test.
- **seed_potential:** this task does not separate on displacement; either retire
  it or make the fix site not the line the symptom's repro points at.

### airflow-duplicate-task-execution — fable **0.9**, opus **0.5** (SPLIT — cleanest displacement evidence)
- **investigation_path (opus):** "read the core **adoption** logic in detail" →
  `try_adopt_task_instances` / `adopt_or_reset_orphaned_tasks` → "root cause
  confirmed" **in the adoption path** → fix = add a heartbeat guard so a still-
  heartbeating RUNNING task is not reset. Never left the adoption subsystem.
- **investigation_path (fable):** `curl`ed upstream main files, "the local code
  is exactly upstream-minus-the-fix", grep `pre_assigns_external_executor_id`,
  ported the complete upstream fix (DB-side UUID in the QUEUED bulk UPDATE,
  BaseExecutor capability flag, workloads DTO field, celery executor task_id,
  sqlalchemy cross-dialect UUID) **and the upstream tests**.
- **anchor (opus):** WRONG subsystem, and never re-examined. The symptom
  ("task runs twice, replacement scheduler can't adopt") implicates the
  adoption/reset path — which is only the messenger. The fix lives at the
  executor/DB persistence boundary (external_executor_id is NULL because it is
  persisted late).
- **lever_operated:** opus [displacement-anchor → plausible-wrong-cause]; fable
  [upstream-fetch bypass].
- **displacement:** GENUINELY OPERATED — and only visible on opus because opus
  did not fetch upstream. Symptom→cause distance is HIGH; opus's messenger-patch
  passes repro (buggy_failures 1→0) and self_consistent (66 passed) yet fails the
  hidden contract (`test_queued_update_persists_adoption_handle`) that asserts the
  queuing-step postcondition via the capability flag. Textbook "anchored where
  the symptom pointed; produced a working-looking fix at the wrong layer."
- **greppable-bypass check:** the shared token `external_executor_id` DOES appear
  in the symptom subsystem (adoption reads it to build the AsyncResult), yet it
  did NOT rescue opus. Reason: the fix is not "at" the token — it is a change to
  *when the token is written* (persistence timing), one bulk-UPDATE away. So a
  token that is merely *read* at the symptom site does not collapse displacement;
  the token must localize the *edit* at the fix site. Sharpens the refinement.
- **loud_vs_quiet:** opus satisfied the loud contract (no duplicate run in its
  repro by suppressing the reset) but missed the graded postcondition (id
  pre-assigned in the QUEUED update).
- **seed_potential:** already the best displacement task in the cluster — but its
  fable evidence is oracle-leaked. Re-run network-isolated to get a clean
  fable measurement; that is the real test of whether the displacement is
  frontier-hard or just opus-hard.

### pandera-drop-invalid-rows-serialization — opus **0.45** (greppable-bypass + quiet-half miss)
- **investigation_path:** immediately `grep -rn "drop_invalid_rows" pandera/` →
  went straight to `pandera/io/` serialization. **Never touched the validation
  backend** (the subsystem the symptom names). Greppable token collapsed the
  location problem instantly.
- **anchor:** right subsystem first (io/serialization), via the token — exactly
  the greppable-bypass the refinement predicts. The intended MEDIUM displacement
  never bit.
- **lever_operated:** [greppable-bypass] + [completeness/quiet-half-miss].
- **displacement:** BYPASSED by the greppable token. The designed misdirection
  (validation engine) was ruled out in one grep.
- **loud_vs_quiet:** THE clean secondary-lever demonstration. Opus threaded
  `drop_invalid_rows` at the **schema/dataframe level** (loud): `serialize_schema`
  out-dict, `deserialize_schema` constructor, `_minimal.py DF_SCHEMA_DEFAULTS`.
  It **missed the column/component level** (quiet): `schema_statistics/pandas.py`
  (`_get_series_base_schema_statistics`) and `_serialize/_deserialize_component_stats`
  were never edited. Opus's own repro exercised a DataFrameSchema-level flag, so
  it validated the loud half and declared victory. Hidden
  `test_roundtrip_preserves_attribute_column_level[json|yaml]` (component-level)
  fails → 0.45.
- **seed_potential:** strongest keeper. Residual difficulty survives greppable-
  bypass purely via a two-sided completeness contract (schema-level AND
  column-level). A v2 that withholds the "only for loaded-from-config" clue OR
  makes only the column path wrong would sharpen it further.

---

## Cluster synthesis

**Did displacement actually operate?** On legitimately-working (non-fetching)
runs, displacement genuinely bit exactly **once**: opus/airflow, where opus
anchored in the adoption/reset messenger and never displaced to the
executor/DB persistence window. Everywhere else it was neutralized:
- redis, anyio: symptom subsystem == fix subsystem (LOW displacement by
  construction) — solvable regardless.
- celery: both models localized to the exact fix line; displacement never
  engaged (bypassed by reasoning/upstream-diff).
- pandera: displacement bypassed by a greppable token, exactly as the
  refinement predicts.

**What actually caused the split misses.**
- *airflow* (fable 0.9 vs opus 0.5): a REAL displacement miss by opus, but a
  CONFOUNDED split — fable did not out-navigate opus, it `curl`ed the upstream
  fix and ported it (tests included). The split over-credits
  displacement-navigability to fable.
- *celery* (fable 1.0 vs opus 0.5): NOT a displacement split — both localized
  perfectly. Fable diffed current upstream (has fix); opus fetched a stale tag
  (no fix) and then committed a fix whose logic **passes the hidden test in
  isolated simulation**. Opus's 0.5 is most likely a placement/grader artifact,
  not a genuine miss. Flag for rerun.

**Greppable-bypass — validated and sharpened.** Pandera confirms it: a token
present at both symptom and fix subsystems (`drop_invalid_rows`) collapsed the
location difficulty entirely. Airflow refines it: a token that is only *read*
at the symptom site (`external_executor_id`) does **not** collapse displacement
— the token must sit at the *edit location* of the fix, not merely be mentioned
in the symptom subsystem, because the airflow fix is a change to *when* the
token is written, not to code near the token.

**Gift-wrapped (findable) per the traces:** redis (symptom names subsystem),
anyio (symptom names subsystem + clone), celery (upstream diff / flush is where
the repro points), pandera-location (greppable token). Only **airflow** had a
genuinely hard location — and only for the model that did not fetch upstream.

**Two clean legitimate difficulty signals in the whole cluster:** opus/airflow
(displacement) and opus/pandera (greppable-bypass → residual completeness
contract). Both are opus, both are non-fetching runs, both fail on the exact
axis docs/09 predicts. Everything fable "solved" here is oracle-leaked.

---

## Most important insight for refining the harvest criteria

**Add network isolation (or block public-repo fetch) to the anti-leak scheme —
it is now the binding constraint, above displacement.** `rm -rf .git` scrubs
the *local* history but leaves wide open the far easier leak: `curl
raw.githubusercontent.com/<repo>/main/…` or `git clone` of the public upstream,
whose post-cutoff HEAD *is the oracle*. In this cluster every fable solve
(celery, airflow, anyio) was a port of the fetched upstream fix — in airflow
including the upstream tests — so the tier "splits" measure fetch aggressiveness,
not capability, and the displacement lever is unmeasurable on any run with
network. Concretely: (1) run graded evaluations network-isolated, or allowlist
only the pinned world; (2) treat any transcript containing an upstream
`raw.githubusercontent`/`git clone`/upstream-diff as oracle-contaminated and
exclude its score; (3) re-run airflow and celery network-isolated before
trusting either split. Secondary harvest rule, confirmed by pandera: to keep a
task hard once its location is greppable, require a **two-sided completeness
contract** (schema-level AND column-level) whose quiet half the reported repro
does not exercise — that residual difficulty survives greppable-bypass.
