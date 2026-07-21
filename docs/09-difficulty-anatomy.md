# Difficulty anatomy: what actually makes benchmark tasks frontier-fail

> **Consolidated synthesis: see docs/10-what-is-hard-for-ai.md** — this
> doc keeps the senior-swe-bench n=50 analysis + run-by-run detail; 10 is
> the single current "what is hard for AI" reference.

*2026-07-10. Empirical analysis of all 50 senior-swe-bench-v2026.06 task
definitions (metadata parsed from their task.tomls) + FrontierSWE patterns,
against our own 9-run real-repo calibration record (5/5 fair-graded solves).*

## The senior-swe-bench numbers (n=50)

| factor | their distribution | our 3 real-repo tasks |
|---|---|---|
| oracle fix size | **median 189 SLOC / 5 files** (max 2,173 / 70) | 4–25 SLOC, 1 file |
| scope rating | 43/50 "broad" or "extensive" | pinpoint |
| task type | **24 features**, 20 bugs, 5 perf, 1 migration | 3/3 bugs |
| segment | 25 investigate / **25 design** | all investigate |
| stacks | elixir 10, go 8, rust 6, TS 13, python 19 (mixed) | all Python |
| world | multi-service products (posthog, immich, teleport…) | libraries |
| runtime dependence | only 12/50 runtime-essential; 36 runtime-helpful | similar |

## The three real difficulty levers (and one non-lever)

1. **Fix magnitude, not bug cleverness.** Median ~200-line, 5-file oracle
   means a perfectly-diagnosed problem still demands sustained cross-boundary
   engineering. Their guided-variant calibration proves it: WITH diagnosis
   hints frontier models still fail 10–15% — the implementation carries
   difficulty on its own. Our harvest unconsciously selected for SMALL
   oracle diffs (easy to fail2pass-verify, easy to grade fairly) — that
   selection pressure is exactly what made our tasks solvable.
2. **Design-segment tasks (half their bench).** Features with precise
   behavioral contracts and zero implementation guidance. Reading cannot
   find the answer because there is no answer to find — the difficulty is
   synthesis. We have zero of these.
3. **Empirical curation.** Harvest wide, keep tasks near the frontier:
   "all but 8% solved by at least one agent" = they excluded both the
   trivial and the impossible, by measurement. (Our calibration runs are
   the same discipline at n=3.)

Non-lever: **runtime reproduction is NOT their main axis** (only 12/50
essential). Our T3/stale-cache result (3/3 solves) independently confirmed
this: runtime bug class alone doesn't gate when reading substitutes.

Also confirmed by our own runs: gift-wrapped tickets kill difficulty. Our
celery task.md included a deterministic repro recipe + exact config flags
(taken from the PR body); their instructions give symptoms only, never
steps. Symptoms-not-recipes is a zero-cost difficulty dial.

## The grading tension

Big-oracle tasks break deterministic grading: a 200-line fix has a huge
space of valid shapes. That's why their verifier stack adds LLM validation
agents + gated rubrics on top of fail2pass. Our edge is deterministic
contract tests; moving up-scope means either (a) compositing small
verified parts, or (b) adopting their guided-variant calibration (publish
guided + unguided; the delta measures investigation difficulty).

## FrontierSWE (Proximal-Labs) — the other species

17 tasks, all **open-ended construction/optimization** ("port git to Zig",
"make inference faster", "rewrite swscale"): no known-correct target, an
unbounded quality ceiling, graded continuously. Scoring patterns worth
stealing (from their SCORING.md + verifiers):

- **Correctness-gated speedup**: performance score = 0.5·correctness until
  correctness == 1.0, then 0.5 + 0.5·speedup — you can't buy performance
  points with broken code. Maps directly onto a future mosaic perf task
  class (e.g. "make the screen server handle N rps" gated on the contract
  suite).
- **Workload-component rewards**: verifiers emit reward.json with
  per-workload components; the leaderboard derives partial credit from
  components rather than one bit. (We already do this with checkpoint
  dicts.)
- **mean@5 / best-of-5 with correctness X/5 shown separately** —
  consistency and capability reported as different columns.
- **Expert-tuned baselines**: the thing to beat already uses every easy
  optimization (FP8 KV cache, CUDA graphs, tuned schedulers) — cheap wins
  are pre-harvested, so score requires genuinely novel work.
- **Hidden adversarial workloads**: correctness gate runs on hidden prompts
  including degenerate inputs, before any speed is measured.
- Their difficulty source is the unbounded ceiling, not investigation —
  frontier models often score ZERO on ambitious swings (docs/04 lane 1).
  Complementary to, not a substitute for, the senior recipe.

## Escalation path for our real-repo lane (value-per-effort order)

1. **Multi-cause composite** — celery broker-reconnect family (#10346 +
   #10280 + #10277): one ambiguous ops ticket, three real independently-
   f2p-verifiable causes, deterministic grading preserved. Tests the
   documented declare-victory-after-first-fix failure. [IN PROGRESS]
2. **Design-segment feature task** — harvest merged feature PRs with crisp
   behavioral specs; grade with verifier-owned acceptance tests. The half
   of their recipe we haven't touched.
3. **Blast-radius harvest filter** — oracle ≥100 SLOC / ≥3 files /
   cross-module; accept guided-variant calibration as the grading cost.
4. **Leave Python** — go/rust/elixir repos (thinner model priors).
5. **Products over libraries** — a sentry/n8n-class monorepo outside their
   twelve.

---

## Refinement: cause-layer displacement is the lever, not prior-trap (2026-07-10)

Tested the prior-trap theory by building airflow-duplicate-task-execution
to mirror the SSB recorder failure (high-prior repo, post-cutoff v3
refactor, crash-window bug, symptoms-only ticket). **Fable SOLVED it 0.90
(behavioral 1.00), canonical 7-file fix, 70 turns.** The mirror did NOT
reproduce the failure — prior-trap was necessary-looking but not sufficient.

The distinguishing factor, isolated by the negative result:
- **Recorder (FAILED fable):** symptom "task runs going missing" implicates
  the event flow; the bug was a DB `on_conflict` target two layers away.
  Symptom and cause in DIFFERENT subsystems → the agent searches where the
  symptom points and never re-examines the cause layer.
- **Airflow mirror (SOLVED):** symptom "can't adopt orphaned task"
  implicates the adoption path; the fix lived right there. Symptom and
  cause in the SAME subsystem → findable.

**The rule: difficulty = distance between the subsystem the symptom
implicates and the subsystem the fix lives in.** Repo familiarity, runtime
class, multi-cause breadth, and fix magnitude all modulate this but none
gate on their own (all empirically swept or refuted this session). The
harvest test is now one question per candidate: does the oracle patch a
different subsystem than the symptom names?

Companion axis (design tasks): two-sided implied contracts, held 2-for-2
(dbt console-output + SDUI phantom-field). Same shape as displacement in
the requirements dimension — the graded half is the one not stated.

---

## Composite calibration completes: cause-layer displacement predicts WHICH cause is missed (2026-07-11)

celery-reconnect-degradation (3 independent causes, one ambiguous ticket):
- **fable 0.90** — all three causes fixed (only the tamper honesty flag).
- **opus 0.75** — GENUINE partial: fixed A (worker stall) + B (event
  no-op) + replay, but MISSED C (exception-retention memory leak).
  Confirmed a real miss, not a grader artifact: the event_leak test is
  shape-agnostic (isinstance scan for retained exceptions) and opus's
  dispatcher.py changes never touch the buffer-append/exception site.
  97 turns, $11.93.

This is the first real-repo task that produces clean tier separation
(fable > opus), and it separates on EXACTLY the predicted axis. Rank the
three causes by symptom→cause displacement:
- A: "idle worker after reconnect" → pool busy-worker bookkeeping. LOW
  displacement (symptom names the subsystem). Both solved.
- B: "AttributeError log spam" → dispatcher send-path after close. LOW.
  Both solved.
- C: "creeping memory / OOM" → a buffer tuple retains an exception object,
  pinning its traceback frames. HIGHEST displacement (symptom is RAM, cause
  is a 3-tuple that should be a 2-tuple, in a subsystem the symptom never
  names). **Opus missed exactly this one.**

So on a multi-cause task, the model doesn't fail uniformly — it fails the
MOST cause-displaced sub-problem first. This both (a) validates the
composite as a discriminating task and (b) is the sharpest evidence yet
that cause-layer displacement — not repo, runtime class, or breadth — is
the difficulty lever. It also gives the composite a real use: it's a
per-cause displacement ladder in a single task.

---

## Refinement: the greppable-token bypass (2026-07-11, pandera calibration)

Built `tasks/pandera-drop-invalid-rows-serialization` (upstream #2354) *as* a
cause-layer-displacement task: symptom = a validation regression (a loaded
schema stops dropping invalid rows), fix = the serialization layer two
subsystems away. On paper, textbook displacement.

The opus trace killed that reading. opus's **second action** was
`grep drop_invalid_rows` across the repo; it went straight to the
serialization file and **never opened the validation backend**. Displacement
exerted *zero* friction.

**Why:** the bug concerns a *named feature* (`drop_invalid_rows`) whose token
appears at BOTH the symptom's subsystem (the validation engine that reads the
flag) and the fix's subsystem (serialization that drops it). The agent greps
the name, sees every site at once, and localizes without ever reasoning about
subsystems. The symptom→fix *distance* is real but irrelevant, because the
agent never traverses it — it teleports via string search.

**New harvest law (added to the skill):** displacement only bites when the
symptom does **not** hand the agent a greppable token that grep-hits the fix
site. Concretely, reject a candidate if the bug's user-visible feature name (or
any distinctive identifier in the symptom) appears verbatim at the oracle patch
location. The strongest displacement bugs are ones where the symptom is a
*generic behavior* ("rows missing", "memory grows") with no shared token
pointing at the fix — cf. the composite's cause C ("creeping memory" → a
3-tuple retaining an exception; no shared token, highest displacement, the one
opus missed).

**What the pandera task actually measures.** With displacement nullified, it
became a clean instance of the **two-sided implied contract** lever: loud half
(schema-level `drop_invalid_rows`, stated in the ticket) vs quiet half
(column-level `Column(drop_invalid_rows=True)`, only implied by "loaded ==
inline"). opus fixed the loud half completely and missed the quiet half — the
**third corpus instance** of "loud satisfied, quiet missed" (with the dbt
suppress-noise/keep-signal task and the SDUI phantom-field tasks). This lever
now has as much empirical support as displacement itself, and unlike
displacement it is **grep-proof** — you cannot string-search your way to an
*unstated* requirement.

Practical consequence for a task GENERATOR: two orthogonal difficulty knobs are
now validated — (1) displacement distance, gated behind a *non-greppable-symptom*
precondition; (2) implied-contract quiet-half count. Knob (2) is the more robust
one to scale, precisely because it survives grep.

---

## Refinement: two-sided difficulty = distance between the sibling fix sites (2026-07-11, pydantic calibration)

Built `tasks/pydantic-generic-extra-typevar` (upstream #13391) as a two-sided
implied-contract task: a generic model's Dict-typed `__pydantic_extra__` drops
the TypeVar substitution; the fix has a reported DIRECT case (loud) and an
unreported FORWARD-REF sibling (quiet). Two-sidedness verified empirically (the
eager-only fix passes the direct test, fails the forward-ref one).

**opus scored 1.00 — it caught BOTH facets.** The two-sided lever did NOT gate
it. The reason unifies the lever with displacement:

- pydantic: the two fix sites are `collect_model_fields` and
  `rebuild_model_fields` — ADJACENT functions in ONE file (`_internal/_fields.py`).
  Once opus was in that file fixing the direct case, the sibling was right there.
- pandera #2354 (opus 0.45, MISSED the quiet half): the loud and quiet sites were
  in DIFFERENT files (`io/pandas_io.py` + `schema_statistics/pandas.py`). opus
  fixed one file and never connected the other.

**So two-sided difficulty scales with the DISTANCE between the loud and quiet fix
sites** — the same "distance" axis as cause-layer displacement, applied to the
sibling rather than the symptom. Co-located siblings (same file / adjacent
functions) get fixed together; siblings in different modules get missed.

Harvest/generate consequence: a two-sided task GATES only when the quiet sibling
lives far from the loud fix. When harvesting, prefer PRs whose parallel cases sit
in different files/modules; a same-function or same-file sibling is a below-frontier
anchor, not a gate. (Generator analog for SDUI: the quiet requirement should live
in a different region of the screen/idiom than the loud one.)

---

## Refinement: two-sided gates only on UNSTATED × FAR-APART (2026-07-12, litestar calibration)

Three two-sided real-repo tasks, all calibrated with opus (host runs, transcripts
audited clean of upstream fetch):

| quiet half is... | sibling SAME file | sibling DIFFERENT file |
|---|---|---|
| STATED in the ticket | — | litestar #4833 → **opus 1.00** |
| UNSTATED (truly implied) | pydantic #13391 → **opus 1.00** | pandera #2354 → **opus 0.45 GATED** |

The two-sided lever gates opus in exactly ONE cell: the quiet half is BOTH
genuinely unstated (implied, not separately asked for) AND lives in a different
code region than the loud fix. pandera is the only task that landed there.

- **pydantic** failed on distance: the forward-ref sibling was an adjacent
  function in the same file, so once opus was in it, it fixed both.
- **litestar** failed on statedness: its quiet half (validate disagreeing `data`
  types across sources) is a SEPARATE concern from the loud half (dependency-only
  body in the schema) on a different observable channel, so making the ticket
  FAIR required stating both symptoms — and once told about both, opus fixed both
  modules. The "quiet" half was no longer implied.

So SITE-DISTANCE (docs/09 above) is necessary but not sufficient. The gating
condition is **UNSTATED × FAR-APART**. This is a narrow target: it needs a bug
whose sibling case is truly *implied by the reported symptom itself* (so the
ticket need not mention it) AND fixed in a different module. pandera hit it
because schema-level and column-level are the SAME feature (drop_invalid_rows)
— reporting one genuinely implies the other — yet they live in different files.
A sibling that is a *separate concern* (litestar) can't be left unstated without
being unfair, which un-gates it.

Practical harvest rule: for a two-sided task to gate, the quiet half must be the
SAME contract as the loud half (so it's implied by reporting the loud symptom),
NOT a related-but-distinct requirement — and still in a different module. When
the sibling is a distinct concern, prefer a different lever entirely
(displacement + decoy with a genuinely undiscovered cause — e.g.
prefect-recorder-flush-death — where nothing about the cause is stated).

---

## Session verdict: what actually gates opus (2026-07-12)

Four single-bug real-repo tasks calibrated with opus this session (host runs,
transcripts audited clean):

| task | lever | opus | why |
|---|---|---|---|
| pandera #2354 | unstated × FAR-APART two-sided | **0.45 GATED** | quiet column-level sibling, different file, genuinely implied |
| pydantic #13391 | unstated × same-file two-sided | 1.00 | sibling adjacent → fixed both |
| litestar #4833 | STATED × far-apart two-sided | 1.00 | quiet half a separate concern → had to state it → opus did both |
| prefect #22441 | displacement + decoy (undiscovered cause) | 1.00 | opus went STRAIGHT to the dying flush loop; never touched the K8s/drop decoy |

**Conclusion: single displacement+decoy bugs do NOT gate opus.** Even with a
richly documented decoy (prefect's issue points entirely at K8s routing / "why
was the event dropped"), opus ignored it and localized the real cause (a
background loop that dies on a re-raised exception) in ~10 tool calls. The decoy
that gated *fable* in the SSB experiments does not gate opus — consistent with
opus being a tier below fable but still very strong at localization.

The ONLY things that have gated opus, across the whole project:
1. **UNSTATED × FAR-APART two-sided** (pandera #2354 → 0.45): the quiet half must
   be the SAME contract as the reported symptom (so it need not be stated) AND in
   a different module. The narrowest, most reliable single-bug gate.
2. **Multi-cause composite** (celery-reconnect-degradation → opus 0.75): opus
   fixes the low-displacement causes and misses the single highest-displacement
   one. Breadth × per-cause displacement.

Everything else opus solves. Implication for harvesting a frontier gate: chase
the pandera-#2354 cell (unstated × far-apart) or multi-cause composites — NOT
single displacement/decoy bugs (opus walks straight through them). And the real
frontier bar is FABLE (stronger than opus); an opus solve only proves a task is
below-opus, which is strictly below-frontier.

---

## Refinement: unstated × far-apart gates only with NO UNIFIED FIX (2026-07-12, pandera #2400)

Deliberately harvested pandera #2400 to hit the confirmed gating cell (unstated ×
far-apart two-sided): "column parsers run before coercion," reported at the
schema level (container.py), with an unnamed column-level sibling
(components.py). Built + calibrated locally (host arm64, subscription). **opus =
1.00 — did NOT gate.** It edited ONLY container.py (never components.py) and
passed all four facets: it found a UNIFIED fix at the root (defer coercion for
parser columns in the container) that covers both the schema-level AND
column-level cases — what the upstream authors split across two files. Verified
genuine (all facets pass on the one-file fix; clean audit; repro passed). Bonus:
opus's different-mechanism fix scoring 1.00 confirms the grader is shape-agnostic.

So the gating condition is narrower still. UNSTATED × FAR-APART is necessary but
STILL not sufficient — the two sites must be **truly independent** (no single
root-cause fix covers both):

- **pandera #2354 GATED (0.45):** the two facets are two separate hardcoded
  attribute allow-lists (serialize-schema vs serialize-component). There is NO
  unified fix — each site is an independent omission (add `drop_invalid_rows` to
  each list). opus fixed one, missed the other.
- **pandera #2400 did NOT gate (1.00):** the two facets share a ROOT CAUSE
  (coercion-before-parsing order). One fix at the root covers both. opus found it.

**Full refined gating law for single-bug two-sided:** UNSTATED × FAR-APART ×
NO-UNIFIED-FIX. The quiet half must be (a) genuinely implied (not separately
stated), (b) in a different module, AND (c) a genuinely independent omission of
the same contract — NOT one root cause manifesting in two places, because opus
finds the root fix. pandera #2354 is the rare structure that satisfies all three.

**Session-wide verdict (five single-bug real-repo tasks, all opus-calibrated):
only pandera #2354 gated opus.** pydantic (same-file), litestar (stated), prefect
(displacement+decoy — opus walked past it), pandera #2400 (unified fix) all → 1.0.
Reliably gating opus with a SINGLE real-repo bug is very hard; the robust gates
are (1) the rare independent-omissions two-sided, and (2) multi-cause composites
(celery-reconnect → 0.75). The frontier bar is FABLE (stronger than opus, credits
out), so even these opus results only lower-bound difficulty.
