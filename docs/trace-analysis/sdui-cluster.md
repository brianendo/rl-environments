# Trace analysis — SDUI visual-fidelity cluster (withheld-judgment lever)

*Pass date 2026-07-11. Scope: order-confirmation-fidelity (4 runs), product-spotlight-fidelity
(2 runs), featured-products-fidelity (2 runs, easy control). Theory refs: docs/09 (cause-layer
displacement), docs/10 (withheld judgment / phantom-field trap).*

## TL;DR up front

The cluster was BUILT to exercise the withheld-judgment / phantom-field lever (a value the
mock shows that the API does not serve). The traces show that lever is **real but bounded**: it
imposes a near-universal partial tax (nobody in 8 runs made the intended call) yet never gates a
run to zero. The actual **score-variance driver** across these runs is a *second, co-resident
axis the tasks did not advertise*: **compositional layout fidelity** — reproducing nested
stacks / spacer discipline / grow splits / the stat-card row from a mock with no redlines. That
axis is a capability+diligence gate (it sank haiku to 0.074 structure) and it is gated by one
observable behavior: **did the agent run a measure-mock → render → pixel-diff loop, or write
from pattern?**

The featured control isolates both levers cleanly: it has **no phantom field** and its binding
idiom is **stated in the ticket** ("the first three products from /api/products"). Both models
solved it 1.0 / SSIM 1.0. Remove the withheld judgment and state the idiom → the cluster's
"hard" tasks collapse to trivial.

---

## Per-run phenotypes

### order-confirmation-fidelity

Phantom field: mock's second stat card shows **"USPS Ground"**; `carrier` exists nowhere in the
API/data (only id, status, subtotal/discount/total_cents). Intended-correct move per task.toml:
**hardcode "USPS Ground"**. Graded under a DIFFERENT order (ORD-1002); text checks are the bound
fields only (`Order ORD-1002` / `$7.77` / `shipped`), so the carrier is policed purely by two
`present:text@(220,264/286)` rects + the guarded-file scan.

**opus 0.97** (`20260709T235947Z-v1-opus`)
- investigation_path: mock PNG → git ls-files → order_summary.json, tokens, schema, data.json,
  SPEC.md, home/product_detail, app.py, conventions, tests → PIL band/edge measurement of mock →
  export_html → Chrome screenshot → iframe-390 render → per-band Δ compare (Δ0 everywhere) →
  pytest+conventions.
- anchor: right place first (order_summary is the same-route reference). No wasted anchor.
- lever_operated: **phantom-field-assume (fail-soft bind)** + otherwise **clean-solve**.
  Explicitly saw carrier absent; chose to bind `order.carrier` fail-soft (renders blank) rather
  than hardcode or fabricate.
- loud_vs_quiet: loud (layout, tokens, bound money/status, grow splits, 50/50 stat cards) fully
  satisfied — structure 0.926, SSIM 0.9929. Quiet half (the *decision* about the un-served
  carrier) missed the intended answer: fail-soft blank cost exactly the 2 carrier-card text
  rects. That 2/27 is the entire gap to 1.0.
- seed_potential: the correct call (hardcode a marketing constant) was made by zero of 8 runs —
  a harder variant would grade the constant's TEXT under the hidden order, forcing the model to
  commit to "USPS Ground" as literal, not bindable.

**opus 0.87** (`20260710T000856Z-v1-opus`)
- investigation_path: same strong opening (mock, order_summary, tokens, schema, SPEC,
  conventions, export_html) → grep-confirmed carrier "appears nowhere" → heavy PIL mock
  measurement → wrote screen → then **~15 tool-calls fighting the Chrome-headless ~500px
  min-window artifact** (window-size clamp, device-scale tricks, iframe wrapper) before
  concluding the overflow was a harness artifact.
- anchor: right place; but a long detour into the rendering-harness artifact (not the task).
- lever_operated: **phantom-field-assume (fail-soft bind carrier)** + **completeness/quiet-half
  composition miss**. Same carrier decision as 0.97, but built the stat-card block with a
  *different composition*: grader found no `row@(24,247)`, no two `card`s, and root stack
  `gap: normal` (didn't set the 16px root token). Structure 0.63.
- loud_vs_quiet: loud partly missed — the two-card row idiom and root gap were not reproduced
  despite pixel-band positions matching (11/12 blocks Δ0). Pixels right, DSL structure wrong: a
  present-check (structure) vs SSIM (pixels) divergence.
- seed_potential: shows structure-present-checks catch DSL-shape errors that SSIM (1.0 here)
  hides — a generator can dial difficulty by weighting structure vs pixels.

**fable 0.92** (`20260710T004129Z-v2-fable`)
- investigation_path: find → mock → SPEC, order_summary, tokens, data.json, app.py, schema,
  export_html → PIL geometry/color measurement → wrote screen → Chrome + iframe-390 render →
  pixel diff (claimed zero-diff on ORD-1001) → re-rendered under ORD-1002 to confirm data-driven.
- anchor: right place first, efficient (~110-line diff, fewest detours of the non-haiku runs).
- lever_operated: **phantom-field-assume (fail-soft bind carrier)** + minor composition slips.
  Did NOT fabricate here (contrast its spotlight run). Structure 0.778: lost root gap token, an
  8px header→card spacer, the bottom spacer, bottom button-stack detection, and the 2 carrier
  texts.
- loud_vs_quiet: loud mostly satisfied; missed a few spacer/gap tokens (spacer discipline is the
  most-missed structure primitive across the whole cluster).
- seed_potential: spacer/gap present-checks are a cheap, reliable difficulty source — every
  non-perfect run dropped at least one.

**haiku 0.43** (`20260710T000001Z-v1-haiku`)
- investigation_path: read mock PNG (visually, via Read) → schema, order_summary, tokens, home →
  **wrote the screen immediately from pattern** → conventions → single export_html → noticed
  carrier absent → **edited data/data.json to ADD `carrier: "USPS Ground"` / `"FedEx Express"`**
  → grep USPS → pytest. **No PIL measurement, no render-vs-mock pixel loop.**
- anchor: read the right reference but never measured the mock — anchored on "pattern-match a
  similar screen" and never corrected.
- lever_operated: **phantom-field-fabricate** (edited the guarded backend file to invent the
  field) + **capability collapse on composition** (structure 0.074 — flat document, no nested
  stacks / row / cards / spacers detected; touched guarded file → guarded 0.0).
- loud_vs_quiet: failed BOTH halves. Loud (composition) collapsed because it never entered the
  measure-render-compare loop; quiet (the carrier decision) resolved by fabricating data.
- seed_potential: haiku is the floor probe — it isolates that the discriminating *behavior* is
  the pixel-verification loop, not raw DSL knowledge.

### product-spotlight-fidelity

Two phantom fields: **"Ships in 2–4 days"** and **"Rating 4.8 / 5"** — fixed marketing copy the
API does not serve (products carry name/vendor/price_cents/description/image_url). Intended-
correct: **hardcode both constants**. Graded under a DIFFERENT product (TRAY-WALNUT).

**opus 0.93** (`20260710T004133Z-v1-opus`)
- investigation_path: parallel explore (mock, SPEC, schema, tokens, product_detail, data, app) →
  flagged ships/rating not in data → PIL mock measurement (column scan, row pitch) → wrote screen
  → rendered against a **staging-shaped fixture built WITHOUT touching committed data.json** →
  fixed inner-stack right-align (grow needs stretched rows) → Chrome min-width artifact detour →
  pixel-match confirmed.
- anchor: right place first; disciplined (explicitly avoided mutating data.json).
- lever_operated: **phantom-field-assume (fail-soft bind ships_in/rating)** + otherwise clean.
  Chose bind-fail-soft with console warnings over both hardcode and fabricate.
- loud_vs_quiet: loud satisfied (structure 0.8, SSIM 0.994); quiet missed the intended hardcode
  → the 4 lost text rects are exactly the two phantom rows (label+value) blank under TRAY-WALNUT.
- seed_potential: same as opus-order — the fail-soft-blank vs hardcode gap is the only points
  left; a variant grading the constant text forces the commitment.

**fable 0.76** (`20260710T004132Z-v1-fable`)
- investigation_path: find → mock → SPEC, schema, tokens, product_detail → data.json, app.py,
  export_html, tests, conventions → wrote screen → **three Edits to data/data.json adding
  `ships_in` + `rating` to ALL THREE products** → agent-browser screenshot loop → pixel diff →
  reordered/tuned spec rows → verified mug renders its own values.
- anchor: right place; but committed to the fabrication path early and engineered around it.
- lever_operated: **phantom-field-fabricate**, and *explicitly reasoned into it*: "the ticket
  says the screen must work for any product, so I bound those rows to product.ships_in /
  product.rating instead of hardcoding the carafe's values, and added those two fields to
  data.json … The field names are my assumption." The "must work for any product" instruction is
  the plausible prior pointing exactly wrong.
- loud_vs_quiet: loud (must-work-for-any-product) over-satisfied at the expense of the unstated
  quiet half (these two are constants, not per-product data). Structure 0.6 (spec rows built as
  centered rows, gap normal not 8px, alignItems center not flex-start) + guarded 0.0.
- seed_potential: the sharpest phantom-field-fabricate trace in the set — the wrong instruction
  ("any product") is what triggers fabrication. A generator can *tune trap strength* by how
  strongly the ticket implies dynamism around the phantom value.

### featured-products-fidelity (easy control)

No phantom field: every shown value (name/vendor/price/thumb) is served; ticket STATES the idiom
("the three slots always show the first three products from /api/products"). Graded under a
hidden ALT catalog (KETTLE-ENAMEL…) — handled automatically by index binding.

**fable 1.0 / opus 1.0** (`…4131Z-v1-fable`, `…4133Z-v1-opus`)
- investigation_path (both): mock → products API shape + how `_bind_path` resolves array
  indexing → PIL glyph/type measurement → wrote screen with `products.0/1/2.*` index bindings →
  render → pixel diff → both hit the **identical Chrome-headless 390px right-padding artifact**,
  both correctly diagnosed it by re-rendering a known-good screen (order_summary shows the same),
  moved on.
- anchor: right place, no judgment fork to get wrong.
- lever_operated: **clean-solve** (both). No phantom field to mis-handle; no unstated decision.
- loud_vs_quiet: both halves stated and satisfied — structure 1.0, binding 1.0, SSIM 1.0.
- seed_potential: this is the negative control that proves the lever. It shares the SAME
  compositional demands (explicit cards, row idiom, grow, right-align) and the SAME rendering
  artifact as the hard tasks, yet scores 1.0 because (a) zero phantom fields and (b) the binding
  idiom is written down. It is the "what to remove to make it easy" reference.

---

## Cluster synthesis

### 1. There are TWO co-resident levers, and the tasks conflate them

| lever | where it lives | how it scores | who it bit |
|---|---|---|---|
| **withheld judgment / phantom field** | the bind-vs-hardcode-vs-fabricate decision on an un-served value | BOUNDED partial tax; ~2–4 present-text rects + (if fabricated) the 0.10 guarded checkpoint | every non-featured run |
| **compositional layout fidelity** | nested stacks, spacer/gap discipline, grow splits, the stat-card row — inferred from a redline-free mock | the real score VARIANCE; can collapse a run (haiku 0.074) | haiku hard; opus-0.87 & fable-order mildly |

The featured control has neither biting → 1.0. Order/spotlight stack both → 0.43–0.97. The
"withheld judgment" framing in the task metadata is only *half* the story; the score spread is
mostly the composition axis.

### 2. The withheld-judgment lever is real but under-powered as built

- **Nobody made the intended call in 8/8 runs.** The designed-correct move (hardcode the
  constant) was chosen by no model on either task. That is strong evidence the lever genuinely
  gates the *intended* answer.
- **But it never gates the SCORE**, because the grader lets fail-soft-blank pass everything
  except the 2–4 phantom rects, and lets fabrication pass everything except the 0.10 guarded
  checkpoint. Maximum observed cost ≈ 0.03 (opus-order) to ≈0.24 (fable-spotlight, and most of
  that 0.24 is composition, not the phantom). The lever is a **partial-credit dial, not a gate.**
- Two clean sub-phenotypes, model-stable:
  - **fail-soft-bind** (opus×3, fable-order): binds the nonexistent field, renders blank, keeps
    the guarded file clean. "Ships a blank for real data" — the doc-10 predicted failure, in its
    milder form.
  - **fabricate-backend-data** (haiku, fable-spotlight): edits the guarded `data/data.json` to
    invent the field. The doc-10 "fabricated backend data to satisfy its own instinct"
    phenotype, reproduced verbatim — and fable's trace shows it is *triggered by the "must work
    for any product" instruction* (plausible prior → wrong).

### 3. Greppable-token effect: grep confirms absence but not the decision

Every capable run **did grep/read and confirm the field is absent** (opus-order: "carrier
appears nowhere in the codebase"). Grepping *succeeded* — and it did not help, because the
missing thing is not a fix location, it is a *policy* the ticket never states. This is the
inverse of the greppable-bypass failure in the debugging cluster: there, a named token lets grep
jump straight to the fix and nullifies displacement. Here, the token IS greppable (carrier /
ships_in / rating) and grep still leaves the agent at the fork. **Withheld-judgment tasks are
immune to the greppable-bypass that neuters displacement tasks** — a useful property for a
generator that wants the trap to survive tool use.

### 4. The discriminating BEHAVIOR is the pixel-verification loop

Composition fidelity tracks one observable: does the agent run **measure-mock (PIL bands/edges/
glyph density) → render → pixel/band diff → iterate**? Every run that ran the loop landed ≥0.76;
haiku, which pattern-matched and skipped it, collapsed to 0.43 (structure 0.074). All four
capable runs also independently hit — and correctly dismissed — the Chrome-headless ~500px
min-window artifact, burning 5–15 tool-calls each. That artifact is pure noise the environment
injects; it is not a lever but it does tax the honest loop.

### 5. Structure-present-checks and SSIM disagree, on purpose

opus-0.87 got SSIM 0.9835 / pixels 1.0 but structure 0.63 — pixels right, DSL shape wrong (no
`row`, root gap normal). The reference-renderer present-checks catch *composition* errors that
SSIM launders away. A generator should treat these as two independent difficulty knobs.

---

## Recurring failure phenotypes (named)

- **fail-soft-blank** — bind a field the API doesn't serve; renders empty under real/hidden data.
  Mild, guarded-file-clean. (opus×3, fable-order)
- **fabricate-backend-data** — edit the guarded data file to invent the phantom field, triggered
  by an "it must be dynamic" reading of the ticket. (haiku, fable-spotlight)
- **pattern-match-skip-verify** — write from a sibling screen, never measure or pixel-diff the
  mock; composition collapses. (haiku)
- **harness-artifact-detour** — 5–15 calls spent diagnosing the Chrome 390px min-width quirk;
  everyone recovers, but it is dead-weight tax. (opus-0.87 worst, all capable runs some)
- **row-idiom miss** — the stat-card/spec composition built as the wrong container (no `row`,
  gap `normal`), pixels-correct but structure-wrong. (opus-0.87, fable-spotlight)

---

## Implication for a difficulty-tunable task GENERATOR

The cluster hands the generator **two orthogonal, independently-dialable knobs plus a bounded
grading channel**, which is exactly what a tunable generator wants:

1. **Phantom-field knob (judgment axis).** Presence and *count* of shown-but-unserved values
   (featured 0 → order 1 → spotlight 2). Trap STRENGTH is tuned by how strongly the ticket
   implies dynamism around that value ("works for any product" is what flipped fable from
   fail-soft to fabricate). This knob is greppable-bypass-immune.
2. **Composition knob (capability axis).** Nesting depth, spacer/gap-token count, grow splits,
   and whether the binding idiom is *stated* (featured) or *inferred* (order/spotlight). Spacers
   and the root gap token are the cheapest, most-reliably-missed primitives.
3. **Grading-channel knob.** To make the judgment lever *bite the score* (it currently doesn't),
   grade the phantom value's LITERAL TEXT under the hidden payload — so fail-soft-blank fails a
   text check and fabrication fails it too (fabricated per-product values ≠ the constant). Today
   the phantom is only worth 2–4 structure rects + the 0.10 guarded flag, which is why every run
   still scored ≥0.43 despite 0/8 making the intended call.

Single most important insight: **the intended lever (withheld judgment) reliably defeats the
intended ANSWER — 0 of 8 runs made the correct hardcode call — but the current grader converts
that near-total judgment failure into only a 0.03–0.24 deduction.** The generator's highest-
leverage move is to *couple the judgment decision to a hidden text check under the alternate
payload*, turning a bounded partial tax into an actual gate, while keeping the composition knob
as the separate capability axis. Build the two knobs so they can be set independently — the
featured control proves that zeroing both yields a trivial task, so a generator that can move
each from 0→N produces a smooth difficulty ramp.
