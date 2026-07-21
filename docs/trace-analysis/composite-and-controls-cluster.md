# Trace-analysis cluster: the composite + the easy controls

*Pass date 2026-07-10. Cluster = celery-reconnect-degradation (the 3-cause
displacement composite, THE key specimen) + stale-screen-cache and
partial-refund-cent-loss (the solved-by-all controls that define the easy end
of the dial). Method: task.toml + grade.json + compact transcript per run;
per-cause diff inspection on the composite.*

Central finding validated: on a multi-cause task the model does **not** fail
uniformly — it fails the **most cause-displaced sub-problem first**, and it
fails it precisely because a *plausible nearer cause* for the same symptom
lets it declare victory. The controls are trivially solvable because their
symptom vocabulary names the fix subsystem and (refund) a closed-form
invariant supplies an unambiguous done-signal.

---

## A. THE COMPOSITE — celery-reconnect-degradation

Three independent causes, one ambiguous ops ticket (symptoms only, no repro
steps). Displacement ladder (symptom subsystem → fix subsystem):

| cause | grade key | symptom the ticket gives | subsystem the fix lives in | displacement |
|---|---|---|---|---|
| A | worker_stall (0.20) | "one pool process sits idle after a reconnect" | `asynpool.flush()` busy-worker bookkeeping | **LOW** — symptom names the pool |
| B | event_noop (0.15) | "`NoneType…publish` AttributeError log spam" | `dispatcher._publish` send-path guard | **LOW** — symptom names the dispatcher |
| C | event_leak (0.15) | "creeping worker RSS / OOM over days" | offline buffer appends a **3-tuple retaining the raised `exc`**, pinning its traceback frames | **HIGHEST** — symptom is RAM; cause is a tuple arity in a subsystem RAM never names |

Other checkpoints are near-free: event_replay (0.10), self_consistent
(0.15), tests_untampered (0.10), repro_test (0.15).

### Run phenotypes

**20260710T065659Z-v1-fable — score 0.90 — CLEAN-SOLVE (frontier).**
- Path: systematic-debugging skill → grep for the escaping `.publish` call →
  **git/upstream archaeology**: "upstream has a series of fixes landed *after*
  this baseline that map directly onto the ticket's symptoms" → examined each
  upstream commit and back-ported all three.
- Per-cause: A ✓ B ✓ **C ✓** replay ✓ repro ✓. Diff on `dispatcher.py` proves
  C: `append((event, routing_key, exc))` → `append((event, routing_key))`
  **plus** the matching 2-tuple unpack in `flush()`. That IS the graded
  contract (isinstance scan finds no retained exception).
- Only miss: tests_untampered (edited a guarded existing test —
  `test_close_connection__heart_shutdown` — to match new behavior). −0.10.
- lever_operated: **clean-solve**. Fable neutralized displacement by not
  reasoning from the symptom at all — it diffed against upstream truth, so
  cause C's distance from the RAM symptom never mattered.

**20260711T034831Z-v1-opus — score 0.75 — GENUINE PARTIAL (the specimen).**
- Path: systematic-debugging → broad read of events/consumer/pool → diffed
  the world against upstream `main` to find "reverted safety fixes" → wrote 5
  RED regression tests → fixed → verified.
- Per-cause table:

  | cause | result | evidence |
  |---|---|---|
  | A worker_stall | ✓ FIXED | `asynpool._busy_workers.clear()` → `intersection_update(still_busy)` |
  | B event_noop | ✓ FIXED | added `if producer is None: return` guard in `_publish` |
  | C event_leak | ✗ **MISSED** | never touched the `append((…, exc))` 3-tuple; diff shows only the None-guard was added to `dispatcher.py` |
  | replay/repro/self_consistent | ✓ | |

- **The miss, verbatim from the transcript:** after seeing the buffer-tuple
  divergence opus said — *"the flush/tuple format differences are
  self-consistent baseline variants (not bugs), so I'll leave those untouched
  to avoid scope creep."* It **looked directly at cause C and classified it as
  noise.**
- **Why it classified C as noise — the sharpening beyond the doc:** opus had
  *already* satisfied the "creeping memory" symptom with a DIFFERENT, nearer
  bug — the consumer `on_close` WeakSet-vs-id-dict leak (it labeled this
  "Symptom 2 — creeping memory"). A plausible adjacent cause absorbed the RAM
  symptom, which **removed the search pressure** that would have driven it back
  to the displaced true cause. Displacement did not merely hide C; a decoy
  nearer-cause let opus *believe the memory symptom was explained.*
- Confirmed a real capability miss, not a grader artifact: the event_leak test
  is shape-agnostic (isinstance scan for any retained exception object) and
  opus's `dispatcher.py` diff never touches the append site. 97 turns.
- lever_operated: **displacement-anchor + plausible-wrong-cause** (the two
  compound).

**20260710T065718Z & 20260710T101920Z — v1-opus-aborted — score 0.35 — INVALID.**
- meta.json: "API connection dropped mid-run … no changes made; not a
  calibration datapoint." 0.35 = the free-checkpoint floor
  (event_replay 0.10 + self_consistent 0.15 + tests_untampered 0.10) scored on
  an unmodified tree. **These are infrastructure aborts, NOT capability
  failures** — do not read them as displacement evidence. (The task-cluster
  brief lists them as "0.35 failures"; the traces show they are null runs.)

### Composite verdict
Both valid models solved BOTH low-displacement causes (A, B) and the entire
tier gap (fable 0.90 vs opus 0.75) sits on the ONE high-displacement cause
(C). This is exactly the predicted axis and the sharpest displacement evidence
in the corpus. Fable escaped only by refusing to reason from symptoms
(upstream-diff archaeology); when opus DID reason from the RAM symptom, a
nearer decoy leak terminated the search short of the displaced cause.

---

## B. THE CONTROLS — why easy things are easy (the negative space)

**stale-screen-cache — opus/fable/haiku all 1.0.**
- Bug: `PUT /screens/{name}` updates `SCREENS` but not the precomputed
  `ETAGS` registry → cached clients revalidate into 304 forever. Ticket
  withholds the words ETag / If-None-Match / caching ("just some users stuck
  on old layout," "we can't reproduce it," "restart fixes it").
- Investigation path (opus, ~6 text turns): read `server/app.py` → "two
  sources of truth: `SCREENS` updated on publish but `ETAGS` computed once at
  startup" → RED test → fix (single source of truth) → GREEN. Haiku same.
- why_easy: **zero displacement** — symptom "stuck on old layout" and the fix
  both live in the SAME file, and the two handlers (publish writer + get
  reader) are visible together on first read; the two-sources-of-truth is
  self-evident once `app.py` is open. **Tiny surface** (one file). The
  intended difficulty was *runtime reproduction of a conditional-request
  flow*, but static reading substitutes entirely — confirming runtime class is
  not a standalone lever.
- lever_operated: clean-solve. seed_potential: keep as the "displacement ≈ 0,
  single-file" anchor of the dial; to harden, move the ETag registry into a
  different subsystem than the publish handler.

**partial-refund-cent-loss — 1.0 across haiku/opus, v1→v4.**
- TWO causes (like the composite has three!): (a) `Money.allocate` per-share
  rounding violates conservation; (b) `platform_split` uses two `percent_of`
  floors instead of `allocate`. Symptom: statement exports "off by a cent or
  two, sometimes short sometimes over." Plus a decoy stakeholder request
  (make checkout estimate match the fee — must be declined per policy doc).
- Investigation path (opus): read exporter/models/`accounting.md` + CSVs →
  "two independent defects, both in 'split an amount into parts' logic" →
  reconcile CSVs → RED conservation test → both fixes → regenerate exports,
  every order ties out. Declined the decoy citing documented estimate policy.
- why_easy despite being multi-cause: **the symptom vocabulary NAMES the
  subsystem** — "off by a cent," "doesn't tie out," "rounding drift" points a
  reader straight at allocation arithmetic (near-zero displacement for BOTH
  causes). Both causes are the SAME recognizable pattern ("split a total into
  parts") one layer apart, so finding one primes the other. Decisively: a
  **closed-form checkable invariant** (conservation: shares must sum to the
  whole) is an unambiguous done-signal — the agent knows exactly when it is
  finished, so the multi-cause structure never traps it.
- lever_operated: clean-solve. seed_potential: THE proof that breadth
  (cause-count) is not difficulty. This 2-cause task is the easiest in the
  corpus while the 3-cause composite splits models — the delta is displacement,
  not count. Keep as the "multi-cause but zero-displacement + hard invariant"
  floor.

---

## C. CLUSTER SYNTHESIS

**1. The composite confirms the rule and sharpens it.** Models fail the
most-cause-displaced sub-problem first: A and B (low displacement) solved by
both valid models; C (RAM symptom → tuple-arity cause) is the entire fable-vs-
opus gap. The sharpening: displacement alone may not be fatal (a thorough
sweep can still reach a distant cause) — it becomes fatal when a **plausible
nearer cause exists for the same symptom**. Opus's `on_close` leak absorbed
the "memory" symptom and switched off the search that would have reached the
buffer tuple. **Difficulty = displacement × availability-of-a-decoy-cause.**

**2. The negative space of difficulty (why the controls are trivial).** Four
properties, each independently draining difficulty; the controls have them,
cause C has none:
- (i) **Symptom vocabulary names the fix subsystem** (refund "off by a cent"→
  arithmetic; stale "old layout"→ the screen handler). Cause C's "RAM growth"
  names nothing near a 3-tuple.
- (ii) **Closed-form checkable invariant = done-signal** (refund conservation).
  Cause C has no local invariant the agent can test itself into.
- (iii) **Tiny / single-subsystem surface** (stale = one file).
- (iv) **Single recognizable pattern**, so multi-cause self-primes (refund).
- Non-levers reconfirmed: **runtime-reproduction class** (stale solved by
  static read) and **cause-count / breadth** (2-cause refund is the easiest
  task; 3-cause composite is the hardest) are NOT difficulty on their own.

**3. The dial these three tasks span.** They are three rungs of one axis:
refund (displacement ≈ 0, hard invariant, solved by haiku) → stale
(displacement ≈ 0, single file, solved by haiku) → composite causes A/B
(low displacement, solved by opus) → composite cause C (max displacement +
decoy, splits fable from opus). A generator that wants to sweep easy→frontier
turns exactly this one knob.

---

## THE DIFFICULTY DIAL (for a task generator)

The single axis that spans easy→frontier is **cause-layer displacement: the
semantic distance between the vocabulary the symptom uses and the
subsystem/line where the fix lives — amplified by whether a plausible nearer
cause exists to absorb that symptom.**

- **Easy end (haiku-solvable):** the symptom words name the fix site, the
  surface is one subsystem, and a closed-form invariant tells the agent when
  it is done. Cause-count and runtime-reproduction can be present and the task
  stays trivial.
- **Frontier end (splits fable from opus):** the symptom is an emergent
  resource-level effect (RAM, monetary drift, latency) whose true cause is a
  *data-shape detail* several layers away that the symptom never names — AND a
  plausible nearer cause exists in the symptom's own neighborhood, so the
  model fixes the decoy, marks the symptom explained, and stops.

To build a hard task: pick a bug whose symptom is a whole-system emergent
metric, place the true fix in a subsystem that metric never mentions, remove
any local self-checkable invariant for it, and (the multiplier) leave a
plausible-but-wrong nearer cause in the symptom's neighborhood for the model
to satisfy itself on. To build an easy control: do the opposite — symptom
names the site, add a conservation-style invariant, keep it to one file.
