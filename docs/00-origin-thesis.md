# RL Environments / Agent Evals — origin thesis

Exploring building **unique RL environments and agent evals** for the
competencies that matter in real software work.

> Brainstormed 2026-05-28/29. This doc captures the founding design thesis;
> the numbered docs that follow are the design record built on top of it.

---

## The one-paragraph thesis

Demand for high-quality RL environments badly outstrips supply — the hubs are
filling with vibe-coded slop. The scarce inputs are **domain expertise**,
**ungameable graders**, and **calibrated difficulty**, and coding is the
highest-value vertical. The whitespace: agents are capable on
*well-specified, verifiable* tasks but unreliable on the **real-work
envelope** around them — investigating from incomplete signals, inferring
unwritten conventions, asking vs. assuming, scoping, backtracking. Nobody has
clean environments for that *because it's hard to verify* — which is the
moat, not the obstacle.

## The design

- **"Can it do the job," not "is it smart."** Economic-competence evals over
  abstract-reasoning benchmarks.
- **Bounded-open tasks with a planted hidden truth.** Deliberately
  underspecify the task; hide the real requirement in the data or in a
  simulated stakeholder. Score whether the agent *surfaced the truth* — not
  whether the artifact matched. Ambiguous *for the agent*, fully specified
  *for the grader*.
- **Hybrid scoring = deterministic spine + thin judge.** Programmatic checks
  for discovered facts / scope decisions / tests (ungameable, RL-grade) + a
  thin LLM-judge only for the irreducibly soft layer (communication clarity,
  efficiency). This is how TheAgentCompany (~71% deterministic / 29% judge)
  and comparable private benchmarks already do it.
- **Work through tools/APIs, not pixels.** GUI/browsing is the biggest
  failure cause in existing workplace benchmarks — but it's a *confound* that
  masks the reasoning signal. Avoiding it *isolates* the competency being
  measured.
- **Target failure-mode cluster:** investigate/hypothesis-test,
  tacit/unwritten rules, backtracking/error-recovery, ask-vs-assume.

## Docs

- [`docs/02-design-craft.md`](02-design-craft.md) — how to actually build & score one (TheAgentCompany + Mechanize + tau-bench templates)
- [`docs/04-difficulty-calibration.md`](04-difficulty-calibration.md) — why tasks get one-shotted (4/4 calibration diagnosis), FrontierSWE reference, v3 dials, grader lessons
- [`docs/05-benchmark-references.md`](05-benchmark-references.md) — hard-benchmark reference library (FrontierSWE, ARC-AGI-3, SWE-bench Pro, SWE-Lancer, τ-bench, METR) + how to find tasks models can't complete
- [`docs/06-sdui-visual-fidelity-task.md`](06-sdui-visual-fidelity-task.md) — flagship task candidate: DSL-constrained UI-from-mock with hybrid visual verification (clean-room SDUI)
- [`docs/07-senior-swe-bench-recipe.md`](07-senior-swe-bench-recipe.md) — the distilled >75%-fail recipe: difficulty mechanisms, instruction voice patterns, and the streamlined real-PR sourcing pipeline (gh CLI + fail2pass + scrub)
- [`docs/08-sdui-gym-plan.md`](08-sdui-gym-plan.md) — THE FLAGSHIP PLAN: mini-SDUI framework ("a framework that kinda works, then have AI fix it") = real-repo world + visual-fidelity env; 5 task classes on the proven grading machinery

---

## Built

- **`tasks/partial-refund-cent-loss/`** (2026-07-09) — first task, per the design above.
  A marketplace storefront (FastAPI) where full-cancellation refunds come up a cent
  short. Planted truth: the bug is in `Money.allocate` (per-share rounding violates the
  documented conservation invariant), used by both refunds *and* payouts — the symptom
  points at refunds only. Difficulty stack: non-local root cause + tacit conventions
  (all money math in `money.py`, enforced by `scripts/check_conventions.py`) + a
  misleading inline comment (CLAUDE.md states doc-over-comment authority) + a
  reward-hackable visible test guarded by hidden conservation-invariant tests.
  Verified: buggy world scores 0.30, correct largest-remainder fix scores 1.00,
  endpoint special-case hack caught by hidden tests (0.60), float-math hack caught
  by conventions (0.10). Next: run frontier models via `run_agent.sh` to calibrate.
