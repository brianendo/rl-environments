# Real-repo task candidates (harvested via creating-real-repo-tasks skill)

*Last harvest: 2026-07-10, cutoff filter merged:>2026-02-01, 18 repos swept
across two sessions. Statuses: VERIFIED = fail2pass empirically confirmed;
SCREENED = metadata checks passed, f2p not yet run; BUILT = task shipped.*

## BUILT

- **celery composite #10346+#10277+#10280** (issue #10273) — reconnect
  degradation, 3 independent causes, one ambiguous ticket →
  `tasks/celery-reconnect-degradation/` (intended majority-fail;
  docs/09 escalation #1).

- **anyio #1145** — cancelled-waiter Lock/Semaphore deadlock →
  `tasks/anyio-lock-cancellation-deadlock/` (v3 grading; statistics
  assertion deliberately ungraded).

- **celery #10346** — worker stall after broker reconnect →
  `tasks/celery-worker-stall-after-reconnect/` (first task on the v3
  verifier-owned grading policy; calibration in progress).
- **redis-py #4014** (issue #3600) — client-side cache invalidation hang →
  `tasks/redis-cache-invalidation-hang/` (calibrated: opus 1.00, fable 0.45-by-policy).

## BUILT (two-sided implied contract)

- **litestar #4833** — `data` declared only in a dependency is dropped from the
  OpenAPI schema (LOUD, `_openapi/path_item.py`) + disagreeing `data` types
  across sources accepted silently instead of erroring (QUIET,
  `_kwargs/kwargs_model.py`) → `tasks/litestar-dependency-only-data/`.
  **FAR-APART two-sided (different modules)** — built against the site-distance
  finding to gate where pydantic didn't. VERIFIED against the minimal loud fix
  (openapi-only leaves both quiet facets failing). Gradient clean incl.
  second-valid-fix 1.00. Pre-fix `7d7eba6c`; static version (scrub-safe).
  Caveat: quiet half is config-validation on a different channel → task.md
  states both symptoms behaviorally; the gate is the module gap.

- **prefect #22441** (issue #21057) — TaskRunRecorder periodic flush loop dies
  silently on a dropped event → "random missing task runs." **THE strongest
  difficulty pick** (recorder-family decoy phenotype that gated fable in SSB;
  non-greppable emergent symptom + documented decoy). **BLOCKED on this Mac:**
  prefect's heavy compiled-dep stack (asyncpg, pydantic-core) hits x86_64/arm64
  arch mismatches under the universal2 python3.11. BUILDABLE via a Linux Docker
  container (consistent arch), which also gives network isolation. → **BUILT
  container-native as `tasks/prefect-recorder-flush-death/` (2026-07-12).**
  In-container f2p verified; grade.py validated noop 0.00 / oracle 1.00. grade.py
  v1 is contract-only (repro/no_regression + calibration are the polish). Pre-fix
  parent of `ac993cbe`; fix in `server/services/task_run_recorder.py`.



- **pydantic #13391** (issue #13369) — a generic model's Dict-typed
  `__pydantic_extra__` drops the TypeVar substitution when parametrized (empty
  JSON-schema additionalProperties + no runtime coercion) →
  `tasks/pydantic-generic-extra-typevar/`. **Robust two-sided:** fix lives at TWO
  independent sites — `collect_model_fields` (direct/eager, the reported LOUD
  case) and `rebuild_model_fields` (forward-ref, the unreported QUIET sibling).
  f2p + two-sidedness VERIFIED empirically (eager-only fix passes the direct
  test, FAILS forward-ref). Gradient QA clean incl. second-valid-fix at 1.00.
  Pre-fix `9dc25d6b...`; static version (scrub-safe). Core maintainer (Viicos).

- **click #3484** (issue #3458) — `get_parameter_source()` returns None during
  convert/eager callbacks. **REJECTED as two-sided (2026-07-11):** the diff
  *looked* two-sided (flag-group arbitration sibling) but the MINIMAL loud fix
  (add early `set_parameter_source`, keep the rest) passes the quiet facet too →
  not a gate. Lesson (now a skill step): verify two-sidedness against the
  minimal loud fix, not the diff. Still a valid single-fix task if wanted.

## BUILT (recorder-mirror)

- **airflow #65711 + #67388 (ashb)** — "tasks execute TWICE after a scheduler
  crash": scheduler dies between dispatching to Celery and persisting
  `external_executor_id`; replacement scheduler can't adopt the in-flight
  task (no AsyncResult handle) → resets and re-queues → duplicate execution.
  Fix: DB-side UUID pre-allocation (gen_random_uuid PG / UUID() MySQL /
  registered uuid4 sqlite) in the same bulk UPDATE that queues; follow-up
  #67388 fixes multi-executor pre-allocation. Merges 2026-04-26/05-25
  (post-cutoff). Pre-fix: parent of f82b765e (and of 2def8027 for the
  follow-up). **Mirrors the SSB recorder failure profile on every validated
  criterion**: high-prior repo whose post-cutoff v3 architecture invalidates
  v2-era priors; symptom-first (duplicate/lost execution); persistence-
  timing/ID-allocation mechanism at the executor↔DB boundary, multi-dialect;
  cross-boundary (7 src files: airflow-core executors + scheduler + ORM
  utils + celery provider); maximum senior provenance. BUILT as tasks/airflow-duplicate-task-execution (v1 = #65594 only; #67388 reserved for v2/composite). f2p verified; gradient noop 0.30 / upstream-shaped 0.90 / clean 1.00. Candidate composite: fold #67388 in as the
  second-cause follow-up.

## VERIFIED — fail2pass confirmed

- **pandera #2354** (issues #1339 + #1357) — `drop_invalid_rows` silently lost
  when a `DataFrameSchema` is serialized to JSON/YAML and reloaded → BUILDING as
  `tasks/pandera-drop-invalid-rows-serialization/`. **Deliberate cause-layer-
  displacement harvest (2026-07-10):** symptom = validation regression (invalid
  rows no longer dropped after a schema round-trip); the validation engine that
  implements `drop_invalid_rows` is provably correct — the 6-line fix lives two
  layers away in `pandera/io/pandas_io.py` (serialize/deserialize) +
  `pandera/schema_statistics/pandas.py`. Pre-fix commit
  `c909293bf541aacb031a1066444fe58c57273426` (parent of squash-merge
  `334067992ec9519947077224f3af036281d889a8`, merged 2026-06-18, post-cutoff).
  f2p VERIFIED: JSON+YAML round-trip contract fails pre-fix (`KeyError`), passes
  after src-only patch. Hermetic (pandas in-memory + json/yaml strings, no
  Docker). setuptools_scm repo → world needs `SETUPTOOLS_SCM_PRETEND_VERSION`.
  Author non-maintainer (RedZapdos123/Mridankan Mandal), merged by core.
  **CALIBRATED opus v1 = 0.45 (2026-07-11) → RECLASSIFIED.** The trace killed
  the displacement reading: opus's 2nd action was `grep drop_invalid_rows`, it
  teleported to the fix and never opened the validation backend — GREPPABLE-
  TOKEN BYPASS (the feature name appears at both the symptom's subsystem and the
  fix's). The task actually gates on the TWO-SIDED IMPLIED CONTRACT: opus fixed
  the loud half (schema-level, stated) and missed the quiet half (column-level,
  implied). Genuine partial, grader fair (contract-coupled). New harvest law in
  docs/09 + skill: reject displacement candidates whose symptom shares a
  greppable token with the fix site. fable run still pending credits.

### Harvest 2026-07-10 (displacement sweep, 16 repos, 4 baskets) — other FAR finds

- **pydantic #13374** — `json_schema_extra` dict dropped when a callable follows
  it in `Annotated`; fix = forgotten `new_js_extra` in `FieldInfo._construct`
  merge branch. FAR, tiny (4 LOC), max-prior repo, **no linked issue**. Best
  max-prior probe if a prior-trap confound is wanted (skipped for the clean
  displacement isolation of pandera).
- **prefect #22316** (issue #22139) — duplicate `flow-run.Late` transitions;
  fix = missing `key=` dedup on `docket.add` enqueue in MarkLateRuns. FAR,
  run/record-dedup family (matches the SSB-recorder failure category). Heavier
  world; hermetic-ish (in-memory/sqlite server tests).
- **tortoise-orm #2200** (issue #2199) — `db_default` on FK/O2O dropped from
  generated DDL; fix in `Apps._init_relations` attribute-copy tuple. FAR/NEAR,
  sqlite-hermetic, non-maintainer, PR body spoils fix site.
- **beanie #1285** (issue #1006) — resolved BackLinks vanish after `save()`;
  fix in `merge_models` post-write util. NEAR→FAR, maintainer, needs Docker Mongo.
- **prefect #22456** (issue #22455) — RRULE anchor computed UTC, interpreted
  local; pure-function validator fix, zero infra. FAR, bot-authored.
- Null veins this window: sqlmodel, peewee, alembic, cattrs, mongoengine,
  dagster (all dependabot/docs/typing-only in Feb–Jul 2026).

## SCREENED — f2p not yet run

- **psycopg #1277** — async pool cancellation handoff race (fixes #1275);
  touches pool.py + pool_async.py + tests. Needs live Postgres (senior-style
  Dockerfile pattern); external contributor.
- **kombu #2479** — SQS transport deadlock (moto-mockable?).
- **urllib3 #5062** — HTTPConnectionPool.urlopen raising FullPoolError.
- **redis-py #4123** — asyncio Pipeline.reset() cancellation leaks pooled
  connection; **redis-py #3982** — PubSub timeout propagation hangs.

## Empty veins this cutoff window (checked, no runtime-fix PRs)

aiohttp, httpx, httpcore, uvicorn, starlette, werkzeug, asyncpg, trio,
dramatiq, arq, sqlalchemy (docs-only), tenacity (static-logic only).

## BUILT + CALIBRATED (unstated × far-apart harvest, 2026-07-12)

- **pandera #2400** (issue #2047) — parsers-before-coercion, schema-level
  (container.py) + column-level (components.py) → `tasks/pandera-parser-coercion-order/`.
  Built to hit the unstated×far-apart cell. **opus = 1.00, DID NOT GATE** — found a
  UNIFIED container.py fix covering both facets. Refined law (docs/09): gating also
  needs NO-UNIFIED-FIX (independent omissions, not one root cause). Grader confirmed
  shape-agnostic. Retained as a below-frontier anchor + a clean fail2pass example.

## BUILT (additive-port harvest, 2026-07-20)

- **redis-py #4114/#4177** — **BUILT 2026-07-20** →
  `tasks/redis-async-maint-notifications/` (the delegation-WINS probe: deep +
  discovery-heavy + ADDITIVE beside the sync twin + contract-briefable — the
  full precondition set of sidekick-harness FINDINGS §2). Maintenance
  notifications ported to the async standalone client; maintainer-authored,
  merged 2026-07-13. Harvest lesson: #4114's GH mergeCommit oid doesn't exist
  (superseded by #4177) — always `git cat-file` the reported merge oid. The
  pre-rework #4114 head doubles as the second-valid implementation
  (dual-oracle gate, 10/10 on both, 9/10 fail at parent). Async-cluster
  tests env-broken even at merge → standalone scope only. See its CHANGELOG.

## SCREENED — feature-task candidates (delegation lane, see docs/13)

*Harvested 2026-07-17 for the sidekick-harness delegation experiments: FEATURE
PRs (not bug fixes) with 3+ separable implementation units, core-author,
merged post-2026-03. Purpose: tasks where delegation STRATEGY differentiates
(unit decomposition, parallel briefs) — see docs/13 for the criteria. f2p not
yet run on any of these (feature analog: PR's new tests must fail at parent).*

- **pandera #2273** (issue #2263) — **BUILT 2026-07-17** →
  `tasks/pandera-geodataframe-support/` (delegation lane; all QA gates green
  incl. second-valid-implementation 9/9 — see its CHANGELOG). Original entry:
  first-class GeoPandas support:
  `pandera.geopandas` entry point + `GeoDataFrameSchema` + `GeoDataFrameModel`
  + docs, +1122/-51 over 18 files, @cosmicBboy (core). **Top pick**: cleanest
  unit structure (entry point / schema / model / docs+tests), clean issue for
  the behavioral ticket, repo already in the stable (pandera tasks exist).
  **f2p VERIFIED 2026-07-17** (local venv, `pip install -e ".[geopandas]"`,
  merge `2e43df78`): fix commit 88 passed / parent 9 failed. CAVEAT: 79/88 PR
  tests already pass at parent — partial geopandas support pre-exists; the
  genuinely new contract is the 9 f2p tests (infer_schema for GeoDataFrame,
  pydantic model schema, +7). Scope the ticket to those behaviors, not the
  PR's full surface, before building.
- **anyio #1153** — **BUILT 2026-07-20** → `tasks/anyio-start-task-handles/`
  (delegation-economics probe; see its CHANGELOG for the f2p gate, the
  vacuous-regex post-mortem, and the second-valid-impl findings). Original
  entry: TaskHandle support in `start()`/`start_soon()` w/ feature
  flag for back-compat, +503/-178 over 10 files, @agronholm (maintainer).
  Units: core API + per-backend impls (asyncio/trio) + tests + docs. Origin
  discussion resolved to issue #332 + PR-body "group consensus". CAVEAT
  (pandera-#2273-style): TaskHandle/create_task pre-exist from #1098 — the
  new contract is handles from start/start_soon + start_value + sync-wrapper
  start + unified TypeError (9→36 f2p tests at merge). Post-merge bug edges
  excluded from graders (#1164 sync_fn stacked fix, #1231/#1233 trio names).
- **anyio #1098** — `TaskGroup.create_task()`, +531/-7 over 8 files,
  @agronholm. Smaller sibling of #1153; fallback.
- **litestar #4801** — generic request body markers, 24 files, @provinzkraut
  (core). Cross-cutting; unit boundaries less clean (marker types thread
  through signature modeling). Repo in stable.
- **litestar #4808** — `di.NamedDependency` + `params.SkipValidation`, 19
  files, @provinzkraut. Two features in one PR — possible two-sided ticket.

Rejected this sweep: pydantic #13430/#13039 (docs/CI chores), pandera
#2366/#2312/#2315 (small config / docs / refactor), litestar #4773-75/#4758
(deprecation chores). httpx/fastapi/sqlalchemy/click/starlette/textual: no
qualifying feature PRs in window.

- **litestar 3-PR composite (4758+4801+4808) — RULED OUT 2026-07-18** after a
  full composability gate. (a) No clean common base: PRs interleave with other
  commits over their 9-day window → real source conflicts (params.py,
  typing.py, 1 test) applying at 4758's parent — survivable (oracle-only cost).
  (b) FATAL: non-hermetic test infra — 7 dependency rungs deep (dev group,
  redis, valkey, asyncpg, pydantic, trio, pytest-xdist, time-machine PINNED <3
  — 3.x removed Coordinates) the suite still wouldn't cleanly collect target
  files (marker gating, --dist=loadgroup, docker_service_fixtures plugin).
  Skill harvest criterion confirmed: favor hermetic suites (pandera = 1
  command; litestar = 10+ and still fighting). Venv ladder recorded here so
  nobody repeats it. Composite design moves to the owned marketplace world
  (3-epic milestone) — structure over provenance for the delegation lane.
