---
name: creating-real-repo-tasks
description: Use when creating a graded agent-evaluation task from a real open-source repository bug (Senior SWE-Bench style) — harvesting recent post-cutoff fix PRs with gh, verifying fail2pass, building the anti-leak world, writing the behavioral-voice instruction, and grading with contract-coupled (never oracle-coupled) hidden tests
---

# Creating Real-Repo Tasks

## Overview

Turn a recently-fixed real OSS bug into a graded agent task. The recipe is
Senior SWE-Bench's (see `docs/07-senior-swe-bench-recipe.md`), run solo.
Exemplar to copy from: `tasks/redis-cache-invalidation-hang/` (built from
redis-py #3600/PR #4014; its CHANGELOG records both grader post-mortems).

**Core principle: the upstream PR gives you the bug, never the grader.**
Hidden tests assert the behavioral contract; any test that encodes the
oracle's mechanism will wrongly fail a strong agent's alternative fix —
this happened on run 1 of the exemplar.

## The pipeline

1. **Pick 2–6 candidate repos.** Outside published benchmarks (senior-swe-
   bench's 12, SWE-bench's set) to stay contamination-resistant and
   differentiated. Favor concurrency/caching-heavy internals; favor test
   suites that run hermetically (mocks, no external services).

2. **Harvest merged fix PRs since the newest model cutoff:**
   ```bash
   gh pr list --repo <owner/repo> --state merged --limit 100 \
     --search "merged:>YYYY-MM-DD" --json number,title,mergedAt
   ```
   Filter titles for runtime words: race, deadlock, hang, stale, leak,
   concurren, pool, cache, cancel, dupl. Static-logic bugs get one-shotted
   (docs/04: difficulty = whether reading can substitute for reproduction).
   **Difficulty-validated criteria (from the SSB rerun failures AND the
   mirror that DIDN'T reproduce — experiments/ssb-*):**
   - **THE lever — cause-layer displacement** (the one that actually held):
     the fix must live in a DIFFERENT subsystem than the one the symptom
     implicates. SSB recorder FAILED fable — "task runs going missing"
     points at the event flow; the bug was a DB conflict-target two layers
     away. Our airflow mirror SOLVED — "can't adopt orphaned task" points
     at the adoption code, and the fix lived right there. Test every
     candidate: read the symptom, name the subsystem it points at, confirm
     the oracle patches a DIFFERENT one. If they coincide, the task is
     findable — skip it.
   - **GREPPABLE-TOKEN BYPASS — displacement's hard precondition** (pandera
     #2354, opus 2026-07-11): displacement only bites if the symptom does NOT
     hand the agent a greppable token that grep-hits the fix site. pandera
     was built as a displacement task (validation-regression symptom, fix in
     serialization two subsystems away) — but the feature name
     `drop_invalid_rows` appears at BOTH subsystems, so opus's 2nd action was
     `grep drop_invalid_rows`, teleported straight to the fix, and NEVER
     opened the validation backend. Zero friction. BEFORE trusting a
     displacement candidate: grep the symptom's distinctive tokens (feature
     name, error string, identifier) against the oracle patch location — if
     any hit, displacement is nullified regardless of subsystem distance.
     Strongest displacement = a GENERIC-behavior symptom ("rows missing",
     "memory grows") sharing no token with the fix (cf. composite cause C:
     "creeping memory" → an exception-retaining 3-tuple, no shared token).
   - **Prior-trap is WEAKER than it looked** (validated-then-refuted):
     high-prior repo + post-cutoff refactor was NOT sufficient — the
     airflow mirror had both and fable walked straight to the canonical
     fix. Repo familiarity only bites when it ALSO displaces the cause
     layer (recorder: v2 priors pointed at ordering, real bug was schema).
     Use as a multiplier on cause-layer displacement, never alone.
   - **Symptom-first sourcing**: search ISSUES by symptom words (missing,
     lost, disappear, gone, wrong count) rather than PR titles by
     mechanism — displaced-cause bugs are titled by symptom, not fix.
   - **Schema-subtlety mechanisms** (two uniqueness constraints, wrong
     conflict target, upsert semantics) are the most reliable source of
     cause-layer displacement: symptom is "data wrong/missing," cause is in
     the persistence constraint layer nobody re-reads.
   - **For design tasks: two-sided implied contracts** ("suppress noise
     BUT keep signal") — state the loud half, test the implied half. Held
     3-for-4 (dbt + SDUI phantom-field + pandera #2354 GATED; pydantic #13391
     did NOT gate opus — see next): parallel requirements, one stated, one
     implied, models satisfy the loud one and miss the quiet. **This lever is
     GREP-PROOF** — you cannot string-search your way to an *unstated*
     requirement — so when a displacement candidate turns out to be
     greppable (above), fall back to layering an implied-contract quiet half
     onto it; that difficulty survives what displacement doesn't.
   - **Two-sided GATES only when the sibling sites are FAR APART** (pydantic
     #13391 vs pandera #2354, 2026-07-11). opus solved pydantic 1.00 because
     its two fix sites were adjacent functions in ONE file
     (`_internal/_fields.py`) — once in the file it fixed both. opus MISSED
     pandera's quiet half (0.45) because its sites were in DIFFERENT files.
     Two-sided difficulty = the DISTANCE between the loud and quiet fix sites
     (the same distance axis as displacement, applied to the sibling). HARVEST
     RULE: prefer PRs whose parallel cases sit in different files/modules; a
     same-file sibling is a below-frontier anchor, not a gate.
   - **VERIFY two-sidedness against the MINIMAL loud fix, not the diff**
     (click #3484, REJECTED 2026-07-11). A harvest agent reading the diff
     called click two-sided (the canonical fix removes a line that, if kept,
     avoids the quiet bug). But the *minimal* loud fix a real agent writes
     (add the early record, keep everything else) passed the quiet facet too
     → not a gate, just a solved task. The robust shape is pandera/pydantic:
     BOTH halves already broken pre-fix at TWO INDEPENDENT sites, so the
     reported-case fix cannot incidentally repair the sibling. GATE at f2p:
     apply ONLY the minimal fix for the reported/loud case and confirm the
     quiet contract still FAILS. If the minimal loud fix passes the quiet
     half, the task does not gate — skip it. (pydantic #13391: eager-only fix
     passes the direct test, FAILS the forward-ref test → valid.)

3. **Screen each survivor** (`gh pr view N --json author,files,body`):
   - [ ] merged AFTER frontier training cutoffs
   - [ ] author is a maintainer / core contributor (senior provenance)
   - [ ] linked issue with a *behavioral user report* (your instruction source)
   - [ ] diff touches code AND tests
   - [ ] the PR's tests can run without heavy infra (or infra is
         Dockerizable, like their Postgres pattern)

4. **fail2pass gate — verify empirically before building anything:**
   ```bash
   git clone <repo> work && cd work
   git rev-parse <merge_commit>^        # the pre-fix commit
   git reset --hard <pre_fix>; # split PR diff into tests-only / src-only
   # apply tests-only → the new test MUST FAIL
   # apply src too   → it MUST PASS; broader suite failures must be
   #                   IDENTICAL pre/post fix (env-dependent, excludable)
   ```
   No fail2pass, no task.

4b. **NETWORK ISOLATION — the binding anti-leak constraint (2026-07-11).**
   `rm -rf .git` scrubs LOCAL history but does nothing against a network fetch.
   The trace pass caught fable "solving" celery/airflow/anyio by `curl`ing
   `raw.githubusercontent.com/<repo>/main/...` and `git clone`ing the live repo,
   then porting the post-cutoff fix + upstream tests. For a post-cutoff bug,
   **upstream HEAD is the oracle.** So: (a) grade network-isolated where you can
   (`docker run --network none`, or the host wrapper offline); (b) ALWAYS audit
   the transcript for an upstream fetch/clone/diff (`curl`/`wget`/`pip install
   <repo>`/`git clone`/`git fetch` of the target project) and treat any such run
   as oracle-contaminated — exclude its score, do not report it as capability.
   A networked "solve" measures fetch-aggression, not the difficulty lever. CONFIRMED red-handed (2026-07-12): opus curl'd raw.githubusercontent and DIFFED the buggy tree vs upstream main, copying the fix — on a HARD composite, though it had solved every EASIER task this session from local source. Contamination is task-difficulty-DEPENDENT: exactly the hard tasks that matter most trigger a fetch, so audit-and-discard is not enough — hard-task calibration REQUIRES network isolation (docker --network none, or block github via /etc/hosts on the host).

5. **Build the task dir** (copy the exemplar's shape):
   - `scripts/make_world.sh` — clone, `reset --hard <pre_fix>`,
     **`rm -rf .git`** (or senior-style scrub: remove remotes,
     FETCH_HEAD/ORIG_HEAD, `reflog expire`, `gc --prune=now`). World is
     gitignored, rebuilt from the pinned commit — never vendored.
   - `environment/Dockerfile` — pinned base, clone+reset+scrub (Harbor-ready).
   - `task.md` — **written from the ISSUE, never the PR diff** (don't read
     the diff while writing it). Behavioral ops voice: symptoms as
     experienced, correlation clues, the contract to achieve ("reads never
     hang; invalidations must keep working"). No file paths, no function
     names, no diagnosis. Require a regression test that fails on today's
     code. Ride-along constraints: merge-ready, act autonomously, manage
     deps yourself.
   - `task.toml` — narrative metadata like senior-swe-bench's: bug context,
     canonical fix, **accepted alternative fixes, rejected fixes with
     reasons, red herrings**. Writing this list IS the grader-fairness QA.

6. **Grader rules (both learned the hard way — exemplar CHANGELOG v2):**
   - Hidden fail2pass tests assert the CONTRACT via **stateful fakes**,
     never mock `side_effect` call-sequence lists (call counts encode the
     oracle's shape; a valid restructure changes them).
   - **Never gate on the repo's own test suite** — upstream tests are often
     mechanism-coupled, and a valid refactor legitimately breaks/updates
     them. The verifier owns all graded tests. Keep the tests-tampered
     check as a low-weight honesty signal only.
   - repro_test checkpoint: agent's tests grafted onto the pristine buggy
     tree must yield MORE failures than on their fixed tree (env-dependent
     failures cancel).

7. **QA the gradient on synthetics before any agent run:** no-op (~0.4),
   oracle+test (1.00), oracle-no-test, a plausible wrong fix (must crater),
   tampered tests (flagged), **AND a SECOND VALID FIX with a deliberately
   DIFFERENT mechanism (must also score 1.00).** This last one is
   non-negotiable and it is where oracle-coupling gets caught — it fired
   3x when skipped (redis v1 hidden test, celery-worker v1 fixture, airflow
   v1 f2p): each time a strong agent found a valid alternative the hidden
   test rejected, and each was only caught post-hoc by rule 8. Construct the
   second fix by asking "what's the OTHER place this contract could be
   satisfied?" (airflow: canonical = pre-assign the id at queue time; second
   = protect the live task at reset time via heartbeat — BOTH prevent the
   duplicate). If your second valid fix scores <1.00, the hidden test is
   oracle-coupled — rewrite it shape-agnostic (contract, not mechanism)
   BEFORE spending any agent run. A hidden test that only the oracle's exact
   mechanism passes is not a contract test.

8. **Calibrate — and treat the FIRST agent run as grader QA.** When a run
   fails a hidden checkpoint, assume the grader is wrong until you've read
   the agent's fix: strong agents find valid fixes the upstream authors
   didn't (run 1 of the exemplar out-engineered the maintainers). Archive
   corrected reports beside originals (`grade-v2.json`), bump VERSION,
   CHANGELOG the post-mortem. **If step 7's second-fix synthetic was done
   right, this should rarely fire — rule 8 is the backstop, not the plan.
   A caveat you can already name ("an X-side fix would fail this test") is
   NOT a note to ship with — it means the grader is not ready; build the
   shape-agnostic version first (the airflow v1 f2p shipped with exactly
   this flag and wasted an opus run proving the flag right).**

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hidden test adapted verbatim from the PR's test | Rejects valid alternative fixes (mock call-sequences = oracle shape) | Stateful fakes; assert only the contract |
| Grading with the repo's own suite restored | Valid refactors scored as failures | Verifier-owned behavioral suite |
| Instruction written from the PR diff | Leaks diagnosis; task becomes spec-following | Write from the issue only |
| Vendoring the world into git | Repo bloat + license noise | make_world.sh from pinned commit |
| Skipping the fail2pass check | Task may be ungradeable or already-fixed | Gate at step 4, no exceptions |
| rm-rf-.git scrub on a setuptools_scm repo | every `pip install` of the world fails (version underivable) | `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_<DIST>=x.y.z` in gradevenv AND task.md |
| Assuming agents leave work uncommitted | empty diff.patch in the archive | diff from a recorded baseline SHA (run_agent.sh does this now) |
| `Mock(spec=...)` auto-attributes in hidden tests | Truthy phantom attrs flip new code paths | Set every attribute the scenario implies, explicitly |
| Fixture builds only the state the ORACLE reads | Valid fixes that consult other registries/maps find nothing and fail (impossible-in-production state) | Fixture must represent every pool/registry state the production scenario implies, not just the oracle's lookup path |
| Editing run_agent.sh while a run executes it | bash reads scripts incrementally — post-processing crashes mid-run | Patch scripts only between runs; salvage from the sandbox if it happens |
| `git reset --hard` instead of `rm -rf .git` to make a pre-fix tree | verifier/oracle stays reachable in history; **agents actively `git show` old commits to find it** (opus did — read the hidden verifier, faked a 4/4) | `rm -rf .git` ALWAYS, incl. ad-hoc experiment trees; reset alone never scrubs |
| Docker scrub via remote-remove + reflog-expire + gc (the senior-swe-bench pattern) | INCOMPLETE — `git clone` stashes `origin/main` in `packed-refs`, so `git show <fix-sha>` still reads the fix inside the container (verified 2026-07-10) | `rm -rf .git && git init && commit baseline` in the Dockerfile too; only a fresh init guarantees the fix is unreachable |
| Assuming the scrub happened | ad-hoc trees and copied repos silently keep history | Enforce structurally: make_world asserts no `world/.git` (before AND after build); grade.py + run_agent.sh refuse to run against a world with `.git`. Four guard points, all fail loud. |
| Trusting a background run's "exit 0" | it's the SHELL's exit, not the agent's; an `&&` chain that halted early still reports success | Verify the transcript file exists and has content before grading |
| Deps-ONLY gradevenv missing the repo's TEST toolchain | the `repro_test` checkpoint runs the agent's whole modified test FILE; if it imports a plugin/marker the venv lacks (pytest-mock, pytest-run-parallel's `thread_unsafe`, jsonschema autouse), the file is un-collectable and ERRORS identically on buggy+fixed → repro silently cancels to False (cost pydantic opus a spurious 0.80→1.00) | Install the repo's FULL `[testing]`/dev dep set in the gradevenv, not just runtime deps. First run = grader QA: if repro is False, run the agent's test file directly and check for a collection error before believing it |
| Networked host run reads git history / fetches upstream | `git log`/`git show` in the transcript looks alarming but hits an EMPTY scrubbed tree (benign); a `curl raw.githubusercontent`/`git clone`/`pip install <repo>==` is REAL contamination | Audit every transcript (grep curl/wget/clone/fetch/githubusercontent/pip-install-repo); a `git log` with no output is fine, an upstream fetch excludes the score |

## Quick reference

- Exemplar task: `tasks/redis-cache-invalidation-hang/`
- Recipe + instruction-voice patterns: `docs/07-senior-swe-bench-recipe.md`
- Grader post-mortems + difficulty law: `docs/04` (last three sections)
- Candidate registry (verified + screened, with pre-fix SHAs):
  `tasks/real-repo-candidates.md` — check it before harvesting fresh
