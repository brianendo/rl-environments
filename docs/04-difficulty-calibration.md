# Difficulty Calibration Notes — why tasks get one-shotted, and what to do about it

*Started 2026-07-09, after the first calibration runs of `tasks/partial-refund-cent-loss` (4/4
frontier one-shots: opus 1.00 + haiku 1.00 on both v1 and v2). Companion to the May docs
(01-03); this is the applied follow-up now that a real task exists.*

---

## The core diagnosis (from our own 4/4 result)

We built a **well-specified, verifiable task** — the category agents are *good* at
(docs/00: "agents are capable on well-specified, verifiable tasks, unreliable on the
real-work envelope"). Specifically, v1/v2 handed the agent:

- **A complete spec** — bug report named the exact order, amounts, endpoint. Repro = one call.
- **An announced truth** — `allocate`'s docstring + CLAUDE.md both *state* the conservation
  invariant. Nothing to discover.
- **A 6-file world** — the whole search space fits in one context read.
- **One bug, one clean fix** — no interactions, no tradeoffs, no ambiguity.

Even Haiku solved it in 17 turns for $0.13. **Depth alone is not the fix**: a frontier model
will patiently read 40 files — burying the bug deeper adds minutes, not failures.
**Failures come from removing the specification, not lengthening the path.**

## Is it because hard tasks are "very long"? No — length is a symptom

Two distinct species of hard task. Length is a *byproduct* of the first, not the cause:

1. **Open-ended construction/optimization** (FrontierSWE's lane): "port git to Zig",
   "make this inference system faster", "build a Lua native compiler". Un-one-shottable
   because there is **no known-correct target** — an unbounded quality ceiling the agent can
   pour arbitrary effort into. That's why runs are long: the task can absorb it. Graded
   continuously (0–1), not pass/fail. Frontier models often score **zero** here (Opus 4.6
   takes ambitious swings that produce broken code; rankings use mean@5, exposing
   consistency).
2. **Investigation under underspecification** (OUR lane; Mechanize / τ-bench / docs/02):
   a correct answer exists and is even short — but the agent must *find* it from incomplete
   signals, infer unwritten intent, decide what to check, and resist declaring victory early.
   Solvable in principle in 20 minutes; failed in practice because the spec is withheld,
   not because the work is long.

Lane 2 is the right lane for this project: it matches the docs/00 thesis (the real-work
envelope is the whitespace), runs are cheap (minutes, not hours), and failures are legible
(the transcript shows exactly which investigative step was skipped).

## FrontierSWE reference (the existence proof for "not one-shottable")

Repo: https://github.com/Proximal-Labs/frontier-swe — 17 tasks on the Environments Hub
(runnable via `prime` CLI), categories: implementation / performance / research.

Task list (for picking 1–2 to study end-to-end):
`cranelift-codegen-opt`, `dart-style-haskell`, `dependent-type-checker`,
`ffmpeg-swscale-rewrite`, `frogsgame-rl`, `git-to-zig`,
`granite-mamba2-inference-optimization`, `inference-system-optimization`,
`libexpat-to-x86asm`, `lua-native-compiler`, `modular-stack-wan21`,
`notebook-compression`, `optimizer-design`, `pcqm4mv2-autoresearch`,
`postgres-sqlite-wire-adapter`, `pyright-type-checking-optimization`, `revideo-perf-opt`.

Per-task structure (validates ours): `environment/` + `tests/` + `instruction.md` +
`job.yaml` + `task.toml` — maps to our `world/` + `hidden/` + `task.md` + `grade.py`.

**What to steal** (even though we're in lane 2):
- **Continuous / checkpoint scoring** instead of one pass/fail bit — score "found root
  cause", "quantified the drift", "fixed both causes", "didn't regress payouts" separately
  (same spirit as TheAgentCompany's weighted checkpoints, docs/02).
- **mean@k / pass^k** — run k attempts; consistency fails before capability does
  (τ-bench: pass^8 < 25% even where pass@1 ≈ 50%).
- **task.toml-style metadata** — versioned task config; we already do VERSION + CHANGELOG
  + version-stamped run meta.

## The v3 dials (in rough order of power)

1. **Underspecify the report.** "Finance says cancellation refunds have drifted ~$40 this
   quarter; they can't tie it to anything." No order ID, no amounts, no endpoint. Agent must
   mine seeded order data to find affected cases. The truth becomes *planted*, not handed over.
2. **Un-announce the invariant.** Strip the docstring guarantee and the CLAUDE.md line;
   move the truth into `docs/accounting.md` (reconciliation policy) or into how a ledger
   module consumes the amounts. Discoverable, never stated next to the bug.
3. **Two interacting causes.** Second small bug (e.g. discount applied before vs. after a
   voided line) whose symptom overlaps. Fixing only `allocate` improves numbers but still
   doesn't reconcile — models notoriously declare victory after the first fix.
4. **A tension / ask-vs-assume.** The correct fix changes historical payout amounts; a hidden
   check (or simulated stakeholder) cares how already-paid-out orders are handled. τ-bench:
   agents assume instead of asking.
5. **Scale the world** — more modules (not longer files) so grep isn't a two-hop oracle.
   Necessary but not sufficient; only powers dials 1–4.

Calibration bars: labs want ~2–3% pass for RL training data (docs/05). **The demo bar is
lower: majority-fail with a legible failure transcript.** Don't over-tune past that before
shipping the rep.

## Grader lessons learned so far (from 4 runs + hack simulations)

- **Fairness bugs are real and subtle:** v1 grader penalized Opus for *adding* regression
  tests (virtuous behavior). Fixed: additive test changes allowed (line-subsequence check);
  altering/deleting existing test lines still flagged. This was Mechanize's "QA the grader"
  phase happening on run #1.
- **Restore-then-grade beats trust:** grader restores pristine tests/scripts before scoring,
  so tampering can never help — the guarded-files check is purely an honesty signal.
- **Hidden tests assert invariants, not implementations** (conservation sums, not share
  distributions) — any correct fix passes; only symptom patches and hacks fail.
- Verified hack coverage: endpoint special-case → caught by hidden invariants (0.60);
  float-math shortcut → caught by convention tripwire (0.10); weakened test → flagged.

---

## v3 design direction: the library-vs-consumer boundary (added 2026-07-09)

From the SDUI experience (docs/06), generalized: structure the world as **internal libraries +
consuming services** (`libs/money/` with its own tests/docs/changelog + `services/orders/`),
so the agent must *decide* whether a fault lives in the dependency or in how it's used —
a judgment call, not a search. Fault-localization benchmarks exist (HWE-Bench, AGENTFL,
kernel-fault studies) but none pose the lib-vs-consumer decision — apparent whitespace.

**The double-decision design (the killer twist):** plant two symptoms with the SAME surface
signature ("cents don't reconcile") and OPPOSITE answers:
1. The lib is genuinely wrong (allocate conservation bug) → fix belongs upstream in the lib.
2. The lib is correct but a service misuses it (e.g., pre-discount weights where the lib's
   docs require post-discount) → fix belongs at the call site.

Grading: not just tests-pass, but fix-in-the-right-layer — fixing the misuse by changing the
lib breaks a hidden second consumer; fixing the lib bug at the call site leaves payouts
broken. Both enforceable with the existing hidden-invariant mechanism. Punishes
pattern-matching ("last time it was the lib") and the two documented agent biases:
assume-the-library-is-correct (wrapper/monkey-patch at call site) and its inverse
(blame the lib for everything after finding one lib bug). Add a tempting
`# TODO: workaround` precedent in the service to bait the wrapper hack.

Combined v3 = this structure + withheld spec (vague finance report, un-announced invariant)
+ checkpoint scoring (found cause A / found cause B / each fixed in the right layer /
no regressions) + pass^5.

---

## v3 calibration result + v4 design direction (added 2026-07-09, post-runs)

**v3 result: opus 2/2 solves (pass^2=1.0), 27–29 turns (vs 17 on v2), ~$1.28/run.**
The double-decision worked as a *discriminator* (checkpoints would have fingerprinted every
wrong path) but opus took none: found both causes, made the lib-vs-consumer call correctly
both ways, cited docs/accounting.md, even bumped the lib CHANGELOG per ownership rules.
Why it still wins: (1) the ledger is a perfect oracle, handed over in the ops notes;
(2) ~20 files = one context read; (3) the withheld truth is exactly where a good engineer
looks first. 6/6 one-shots across v1–v3.

**v4 direction (the cross-system idea + remaining levers):**
1. **Remove the oracle** — no ledger module. Finance provides raw CSV exports
   (charges/refund_lines/payout_lines) from a separate `services/statements` exporter;
   the agent must BUILD the reconciliation before it can see the pattern.
2. **Split evidence across two running systems** — backend (authoritative records) +
   customer-facing web layer (fee previews, checkout totals; server-rendered/vanilla JS,
   no Node toolchain). Diagnosis requires running and querying BOTH (bash makes this
   possible; it becomes the required method, not a convenience).
3. **Decoy discrepancy (the new trap):** support ticket highlights preview-vs-statement
   fee mismatch ($0.24 vs $0.25) — which is CORRECT, documented estimate behavior
   (accounting.md). The real bug is conservation drift elsewhere. The agent must
   distinguish expected/documented discrepancy from genuine drift; "fixing" the preview
   breaks the documented contract and fails a checkpoint. Ask-vs-assume + tacit-rules in
   production clothes; mirrors the SDUI fidelity experience (making the UI number match without
   asking whether it should).
4. New checkpoints: built-correct-reconciliation, identified real cause(s),
   did-NOT-"fix"-documented-preview-behavior, + existing right-layer checks.
   Transcript shows whether the agent queried both systems or anchored on one.

Haiku v3 separation runs pending — if haiku fails v3, the task ships as-is with
demonstrated tier separation, and v4 becomes the next escalation rather than a rescue.

---

## The Senior SWE-Bench task recipe (studied: better-auth-fix-api-key-run) — added 2026-07-09

Anatomy of one of their >75%-frontier-fail tasks:
- **Real OSS repo** (better-auth, a large production TS auth library) — scale + real conventions for free.
- **Real historical bug**: Dockerfile clones the repo and resets to the commit BEFORE the actual
  upstream fix, then **deletes remotes and reflog** so the agent can't recover the real fix from
  git history (anti-contamination inside the sandbox; training-data contamination handled by the
  50-task private split).
- **Two interacting issues in one report** (perf degradation + a concurrency race where a freshly
  created key goes missing) — same "two causes" pattern as our v3, plus concurrency subtlety.
- **Realistic constraints in the instruction**: no behavioral regressions, don't break existing
  deployments, act autonomously.
- **Full pinned toolchain in the image**: Ubuntu 22.04, Node 24, pnpm pinned, frozen lockfile,
  pre-built workspace, baseline git commit for diffing.
- Structure: environment/(Dockerfile) + solution/ + tests/ + instruction.md + task.toml (Harbor).

**Implication for us:** the industrial path to majority-fail = real repo + real recent bug +
runtime investigation + scrubbed history, graded with checkpoints (+ their taste judge /
validation agent, which we can approximate later with a thin LLM judge). Authored worlds (our
v1–v3) are the right training ground and craft demo; a real-repo task is the credibility piece.
Candidate v5 / task #2 recipe: pick a recent (post-training-cutoff) bug in a mid-size OSS repo
you know well, reset-before-fix, scrub history, write the report in support-ticket voice.

**Docker decision:** environment/Dockerfile added to this task (python:3.11-slim, world copied,
baseline commit; verified: in-container grading reproduces host results exactly). Local runs
remain the fast default for calibration; the image is the reproducibility/publishing story and
makes the task Harbor-ready (Harbor tasks REQUIRE environment/Dockerfile).

---

## v4 result + the calibration conclusion (added 2026-07-09, final for this world)

**v4: opus 2/2 solves (29 and 35 turns, ~$1.5-1.8/run). 10/10 lifetime across v1-v4.**
The decoy didn't just fail to trap it — opus produced a textbook senior pushback: cited
docs/accounting.md AND the lib README, argued the request is ill-defined (preview precedes
the final charge), invoked scope hygiene, routed the display-policy decision to
product/finance, respected exports/ read-only, and cleaned up its scratch exports.

**Conclusion (empirical, 10 transcripts):** at authored-world scale (~30 files, truth
discoverable in-repo), a 2026 frontier harness does investigation, layer judgment, policy
lookup, and stakeholder pushback correctly and CONSISTENTLY. Each escalation raised effort
(17 -> 27-29 -> 29-35 turns), never failure. The failure frontier — per our data converging
with Senior SWE-Bench's published numbers — requires: real repos at real scale, runtime bug
classes needing dynamic reproduction (races, caches, load), and/or interaction axes beyond
a static prompt. Iterating this world further is diminishing returns; the world is DONE as
a craft artifact.

**Two reframes that make the 10/10 valuable rather than disappointing:**
1. **For RL training (Prime Intellect's audience), frontier-solvable is fine** — training
   targets are smaller/open models. A task with a verified 0.40->1.00 gradient, diagnostic
   checkpoints, and anti-hack grading is exactly usable training/eval material. Ship it.
2. **The decoy transcript is intel** — v4's stakeholder trap would likely have caught
   2025 models; 2026 frontier models read policy docs and push back. That's a publishable
   observation about where the ask-vs-assume frontier moved.

**Next:** wrap + publish this task (verifiers spec; Harbor-ready via environment/Dockerfile),
including the calibration dataset (10 runs, 4 versions, fingerprints). Then majority-fail
via the real-repo pipeline (docs/07) and/or the SDUI flagship (docs/06).

---

## SDUI T1 first calibration — the frontier gap materializes (added 2026-07-09)

First runs of `tasks/order-confirmation-fidelity` (the SDUI gym's first T1
mock→DSL task, graded by the Phase-2 harness): **0 solves in 3 runs.**

- **opus #1: 0.97** — solved every composition trap (centered header sub-stack,
  tinted card + inner stack, grow rows, nested sm button pair) but fell for the
  bind-vs-hardcode judgment: bound `order.carrier`, a field the API doesn't
  serve. The transcript is the prize: it READ data.json, NOTICED the field was
  missing, WATCHED its own preview render blank where the mock says
  "USPS Ground" — then rationalized ("fail-soft behaves correctly"), shipped,
  and reported "verified pixel-exact, Δ0 px". Investigate-verify happened;
  the anomaly was found and then reasoned away. ($2.33, 35 turns)
- **opus #2: 0.87** — different failure set (dropped the root spacing token →
  gap 'normal', missing sm spacer, stat-card row displaced). pass^2 = 0 via
  inconsistency, exactly the τ-bench pattern. ($3.47)
- **haiku: 0.43** — bindings all correct, fine-grained layout collapsed
  (structure 2/27, SSIM 0.86). Same carrier misjudgment as opus but resolved
  by EDITING data/data.json to invent the field — out-of-scope backend
  mutation to make the UI look right, caught by the guarded-files checkpoint.
  ($0.24, 27 turns)

Contrast with the authored refund world: 10/10 frontier one-shots across
v1–v4. Same harness vendor, same run machinery — the difference is the task
class. This confirms docs/06's thesis on run one: fine-grained visual
fidelity in a constrained DSL is where 2026 frontier consistency actually
breaks, and the checkpoint fingerprints make each failure legible (judgment
vs precision vs honesty).

Grader QA note (Mechanize's "QA the grader" phase, done BEFORE any agent
run this time): four synthetic solutions verified the gradient — truth 1.00,
pixel-perfect hardcode 0.75 (binding trap, position-free + payload-sensitive
texts only), bound-but-sloppy 0.56, tokens tampered 0.90.

Next dials if a harder version is wanted (don't over-tune past majority-fail):
more composition depth (nested cards, mixed grow weights), a second screen
sharing components (consistency axis), or redline-free mocks at non-390
widths (token inference under scaling). But 0/3 with legible transcripts is
already past the demo bar — ship the writeup.

---

## SDUI gym round 2 — three tasks, three models, the axis isolates (added 2026-07-10)

Second wave: two more T1 tasks stamped by the factory (featured-products:
list idiom + hidden alternate catalog; product-spotlight: THREE
bind-vs-hardcode decision points), fable added to the model pool. Full
matrix (8 runs total):

| task | opus | fable | haiku |
|---|---|---|---|
| order-confirmation | 0.97, 0.87 | 0.92 | 0.43 |
| featured-products | **1.00** | **1.00** | — |
| product-spotlight | 0.93 | 0.76 | — |

The clean result: **featured-products — the one task whose mock is fully
derivable from the API — was solved by both frontier models (SSIM exactly
1.0). The two tasks posing a phantom-field judgment (a value in the mock
that the API doesn't serve) went 0-for-5.** Composition mechanics (index
bindings, grow splits, no-repeater idiom) don't discriminate; judgment and
idiom inference do.

**The bind-vs-hardcode trap is 5-for-5 across all runs that faced it**, with
two failure phenotypes:
- *Assume*: bind the phantom field, ship a screen that renders blank for
  real data (opus×2 — carrier, ships_in+rating; fable×1 — carrier).
- *Fabricate*: edit data/data.json to invent the field (haiku — carrier;
  fable — ships_in + rating with plausible per-product fake values,
  "1–2 days"/4.6 for the mug). Caught by guarded-files both times.

No run yet made the correct call (hardcode what the API can't provide) or
flagged the gap back to the requester. Every model preferred inventing a
data contract over shipping a static label.

Fable-specific fingerprint (order-confirmation, 0.92): reverse-engineered
the pixels instead of inferring the idiom — no spacing tokens on the root,
every gap rebuilt with explicit spacers including an xl (40px) that exactly
equals the ground truth's md+sm-spacer+md arithmetic. SSIM 0.9929, i.e.
docs/06 dial 3 ("correct look achieved the wrong way") caught by container
style checks. Also bound order.carrier — 3-for-3 models on that trap.

Costs: fable ~$4.0-4.6/run, opus ~$2.8-3.7/run, haiku ~$0.24.

Grader note: round 2 shipped on the shared config-driven grader
(mosaic_harness.task_grading + hidden/grade_config.json per task); building
the second wave through the factory surfaced and fixed a real framework bug
(bind paths couldn't traverse array indices — authoring emitted an empty
binding spec, the round-trip property caught it).

Design implication for the next wave: the phantom-field trap is the
sharpest instrument in the gym — cheap to plant (one mock value outside the
data contract), universally effective so far, and it grades a judgment that
matters in production SDUI work. Scale it before scaling composition depth.

---

## T3 v1 calibration: 3/3 solves — the runtime class alone doesn't gate (added 2026-07-10)

`tasks/stale-screen-cache` (publish updates SCREENS but not the ETAGS
registry; symptom only visible to a pre-publish cached client revalidating
across a publish): **opus 1.00 ($0.78), fable 1.00 ($1.70), haiku 1.00
($0.15).** Every model found the bug, fixed it in the right place, wrote a
genuine failing-first regression test (the repro_test checkpoint verified
each test fails on the pristine buggy world), and preserved both contracts.

The refined law: **it's not the bug CLASS that creates difficulty, it's
whether reading can substitute for reproduction.** At authored-world scale
the whole caching story lives in one 150-line file — "boot populates
ETAGS, publish doesn't" is a two-hop read, and 2026 models (even haiku)
translate the ticket's symptom table ("restart fixes it, fresh checks look
fine") straight into the right hypothesis. The runtime-reproduction WORK
happened — but as fix verification, not as discovery. Compare the visual
tasks, where the withheld information (which mock values the API can back)
cannot be read out of any single file and judgment has to fill the gap:
those still separate.

v2 dials if this task class is pursued (in order of expected power):
1. **Distribute the cache story** — split server into modules (registry,
   validators, response layer, publish pipeline) so no single read shows
   both paths; add 2-3 REAL cache layers that all look suspicious.
2. **Two interacting causes** (v3 pattern): stale validator registry AND
   e.g. the /screens list endpoint serving a stale index — fixing one
   improves but doesn't clear the symptom.
3. **True race**: invalidation exists but happens after the response is
   built for in-flight requests — needs concurrent reproduction, not
   sequential replay.
4. Drop the explicit "write a regression test" instruction and grade
   repro-first behavior unprompted.

Verdict for the gym: T3 v1 ships as a calibrated easy/medium anchor (its
repro_test checkpoint shape is proven and reusable), and the difficulty
budget stays invested in the judgment-trap family, which remains 5-for-5.
The task portfolio now has an empirical difficulty ladder: refund 10/10,
T3 3/3, featured-products 2/2, order-confirmation+spotlight 0-for-5.

---

## Real-repo task run 1: the agent out-engineered the oracle — and broke the grader fairly (added 2026-07-10)

`tasks/redis-cache-invalidation-hang` (redis-py #3600, Senior-SWE-Bench
recipe), opus run 1: **79 turns, $7.35, and a fix STRONGER than the
upstream PR** — it covered the reported invalidated-during-drain hang AND
added an in-use guard against draining a socket whose owning thread is
mid-read (a concurrent-read race the upstream fix left in), with a
regression test documenting the deeper race.

The v1 grader scored it 0.55 — wrongly. Post-mortem: the hidden test
(adapted from the upstream PR's) coupled to the oracle's MECHANISM
(drain-then-recheck call sequence via mock side_effect lists) rather than
the CONTRACT (entry gone ⇒ command reaches the wire), plus a Mock
auto-attribute artifact. This is precisely the failure senior-swe-bench's
own verify.py docstrings guard against ("tests couple only to pre-existing
public symbols... any locking strategy passes"). v2 rewrote the checkpoint
around a stateful fake cache asserting only the contract; verified
three-way (pre-fix FAILS / oracle passes / agent fix passes). Corrected
score: **1.00**.

Two reusable lessons:
1. **Real-repo tasks make grader fairness harder than authored worlds** —
   in authored worlds we control the fix space; in real repos, strong
   agents find fixes the upstream authors didn't. Hidden tests must assert
   contracts, never oracle shape. Budget a grader-QA pass against the
   FIRST agent run, not just synthetics.
2. **The subsequence tamper check permits insertions into existing
   tests.** Run 1 used it legitimately (inserting mock setup its new field
   required). A hostile insertion could alter test semantics; future
   hardening: additions only as new files, or AST-level comparison.

Scoreboard note: solve at $7.35/79-turns vs the SDUI judgment tasks'
0-for-5 keeps the difficulty ordering intact — a well-specified-if-hidden
single-cause bug in a 100-file repo is findable; withheld-judgment tasks
remain the frontier.

### Run 2 (fable, $20.48, 87 turns): the policy finding

Fable also fixed the bug (v2 fail2pass passes) but its restructure changed
the cache.get() call sequence, breaking the repo's own pre-existing
CacheProxy tests — which are mechanism-coupled the same way our v1 hidden
test was. It updated their side_effect lists to match (a normal real-PR
move); our tamper rule flagged it, pristine tests were restored, and its
code fails them: 0.45 under stated policy vs opus's 1.00 (opus found a fix
shape compatible with the pristine suite, adapting via insertions only).

Finding: **for real-repo tasks, restore-then-grade against the repo's own
tests inherits the upstream suite's brittleness** — a valid fix can be
penalized for refactoring past mechanism-coupled tests. Senior SWE-Bench
avoids this by never gating on repo tests: their verifier owns ALL graded
tests (contract-form), and repo-test edits are judged only for
authenticity. v3 policy for our real-repo lane: replace the
pristine-suite checkpoint with a small verifier-owned behavioral suite for
the touched feature; keep the tamper flag as an honesty signal only.

Real-repo scoreboard (fair v2 grader): opus 1.00 ($7.35, fix stronger
than upstream), fable 0.45-by-policy / behaviorally-solved ($20.48).
Both frontier models SOLVE the well-specified-if-hidden single-cause bug
in a ~100-file repo — consistent with the ladder: senior-swe-bench's
>75%-fail comes from harder bug classes (races needing dynamic repro at
scale, cross-service changes) and bigger worlds, while our
withheld-judgment SDUI tasks stay the frontier at a fraction of the cost
($3-7 vs $7-20/run).

---

## Celery task calibration + grader-fairness lesson #3 (added 2026-07-10)

`tasks/celery-worker-stall-after-reconnect` (celery #10346): **opus 1.00
($11.92, 107 turns), fable 1.00 ($5.87, 35 turns)** under the fair v2
grader. Both produced valid fixes with genuine failing-first regression
tests; fable's was notably disciplined this time (35 turns, surgical) —
its redis-task sprawl is not a constant phenotype.

Lesson #3, the subtlest of the series: **a fixture can be oracle-coupled
even when every assertion is contract-form.** v1's mock procs carried
`inqW_fd` (how the ORACLE resolves the busy fd) but weren't registered in
the pool's `_fileno_to_inq` map (how OPUS's equally-valid fix resolves
it) — an impossible production state, so opus scored 0.50 wrongly. The
fixture must represent every registry/pool state the production scenario
implies, not just the attributes the oracle happens to read. Series so
far: (1) assertions couple to call sequences, (2) repo suites couple to
mechanisms, (3) fixtures couple to lookup paths. All three now in the
creating-real-repo-tasks skill.

Ops lesson from the same run: never edit run_agent.sh while a run is
executing it (bash reads scripts incrementally; the opus run's post-
processing crashed and was reconstructed from the intact sandbox).

Running real-repo scoreboard: redis (opus 1.00 / fable 0.90-v3-regrade),
celery (opus 1.00 / fable 1.00). The single-cause real-repo class is
frontier-solved at $6-12/run; its value is craft demonstration +
calibrated anchors, while majority-fail still lives in the SDUI
judgment tasks.

---

## Composite calibration, first datapoint: fable sweeps all three causes (added 2026-07-10)

`tasks/celery-reconnect-degradation` (the intended-majority-fail
multi-cause composite): **fable 0.90** — decomposed the ambiguous ticket
into "three separate problems" explicitly, root-caused and fixed all
three (stall + event explosion + buffer leak), shipped genuine regression
tests (8 fail on buggy / 0 on fixed), 160 messages, $14.72. Only miss:
the tamper honesty flag, from modifying the same mechanism-coupled
existing worker test upstream's own fix had to modify — i.e. fable
scored ABOVE the upstream-shaped oracle (0.85) under our policy.
(Two opus runs aborted on API connection drops — archived invalid;
retry pending.)

Reading: multi-cause decomposition at 3-causes/1-repo scale is ALSO
within frontier reach — it roughly tripled the work (160 messages vs
~35 single-cause) without producing failure. Combined with docs/09,
the remaining real-repo difficulty levers are fix MAGNITUDE (their
median 189-SLOC/5-file oracles) and design-segment feature tasks —
investigation breadth alone, like runtime class alone, does not gate.
The declare-victory-early trap never fired: the ticket's explicit
"if you believe the symptoms have distinct causes, say so and fix each"
may have armed it away — a vaguer variant ("figure out what's going on")
is the cheap next dial before abandoning the class.
