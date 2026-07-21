# Design Craft — How to Actually Build & Score an Environment

*Templates reverse-engineered from the state of the art. Notably, TheAgentCompany and Mechanize independently confirm the design we derived from first principles.*

---

## Mechanize's 4-phase task lifecycle (the proven recipe)

~1 week per task, solo ownership. — [Mechanize](https://www.mechanize.work/what-working-here-is-like/)

1. **Ideation** — identify a *specific capability gap* in frontier models, design a task to target that weakness. Rule of thumb: *"take your idea, make it 10x harder."*
2. **Grading implementation** — *"a suite of procedural tests (unit, integration, end-to-end) combined with a rubric that tells an LLM grader agent what to check."* (= hybrid spine + judge.)
3. **Quality assurance** — iterate on the grader until *"robust, fair, and deterministic."* **This phase dominates the timeline.** It's where reward-hacking gets designed out.
4. **Failure-mode analysis** — sample many transcripts; produce *"a detailed breakdown of why frontier models fail, confirming it's a real capability gap, not a lack of capability on the part of the task designer."*

**Mechanize's own "good failure mode" examples (= the target cluster):**
- *"fails to proactively communicate a crucial design decision to stakeholders"*
- *"doesn't follow existing codebase conventions when implementing a new feature"* (tacit/unwritten rules)
- *"extensive communication with a simulated stakeholder to debug a subtle visual rendering issue"*

**Reward-hacking war stories to design out:**
- Grader checking for a specific query-param name the model *had no way of knowing* → unfair.
- Ambiguous instructions → model interprets differently / forks the repo → false negative.

---

## TheAgentCompany's scoring mechanism (the template for "partial credit on fuzzy tasks")

- **Checkpoint-based scoring.** Tasks split into weighted checkpoints. Score = `0.5 × (passed/total) + 0.5 × (all-pass bonus)`. Partial scoring reveals *where* the agent derailed (cloned repo ✓, failed coverage ✗, abandoned rest) — that granularity *is* the product.
- **Mixed verification:** ~**71% deterministic** Python state-checks (file created? repo cloned? DB state correct?) + ~**29% LLM-judge** with rubrics/reference outputs for subjective deliverables. Cheap **keyword-match fallback** *before* spending an LLM-judge call.
- **Simulated colleagues:** LLM-backed NPCs (via Sotopia) with detailed profiles, holding info *not* in the task description → forces real communication.

— [TheAgentCompany](https://arxiv.org/html/2412.14161v2)

## τ-bench's mechanism (the template for "probing a hidden-intent user" + reliability)

- **User = an LLM with a hidden objective/scenario.** Multiple sim strategies (llm / react / verify / reflection).
- **State-based grading:** compare final DB state vs. annotated goal state.
- **`pass^k` reliability metric** = "all k attempts succeed" (vs `pass@k` = "at least one"). Exposes *consistency*, an underexploited scoring axis.

— [τ-bench](https://github.com/sierra-research/tau-bench)

---

## The synthesized design

**Mechanism: bounded-open task + planted hidden truth.**
- Underspecify the task on purpose. The *truth* of what's needed is hidden — planted in the data/logs, or held by a simulated stakeholder who only reveals it if asked the right question.
- Score whether the agent **surfaced the truth**, not whether the artifact matched. The agent walks in fog; the grader holds the map. Requirement: **one underlying truth, many ways to discover it, clear evidence of discovery.** (Failure mode to avoid: *many* valid truths → unscorable.)

**Scoring: hybrid.**
- *Deterministic spine* — programmatic checks on discovered facts + scope/decision correctness + hidden acceptance tests + investigation tool-calls actually happened. Ungameable, RL-grade.
- *Thin judge* — LLM rubric *only* for clarity/efficiency of stakeholder communication, where nothing objective exists.

**Isolate the competency: tools/APIs, not pixels.** GUI/browsing is the dominant failure cause in TheAgentCompany and a *confound* that masks reasoning. Working through structured tools isolates the signal (investigate / ask / scope / backtrack).

**Target one failure mode per instance:**
| # | Failure mode | How to force it | Status in field |
|---|---|---|---|
| 1 | Ask vs. assume | Task impossible to do right without eliciting a hidden constraint | τ-bench: agents assume; wide open |
| 2 | Investigate / hypothesis-test | Truth in data behind a red herring; obvious fix is wrong | core SWE gap |
| 5 | Tacit / unwritten rules | Correct behavior depends on conventions in no doc | Mechanize-confirmed; wide open |
| 6 | Backtracking / recovery | A plausible path that must be abandoned | long-horizon failure |

## Worked example (v0 sketch) — "Notifications are broken for some users"

- **Ticket (agent sees):** *"Users say they've stopped getting message notifications. Look into it and fix it."* (underspecified)
- **Map (author holds):** a rate-limiter shipped 3 days ago silently drops message-notifs for users with >500 connections (anti-spam). PM doesn't know it exists.
- **Fog:** truth is in queryable logs/metrics (drop correlates w/ connection count + deploy date), not the send-code. Simulated PM reveals "~3 days ago, power users" *if asked*. The naive fix (rip out the limiter) breaks spam protection.
- **Hybrid scoring:**
  - Spine: findings name rate-limiter + connection-count + deploy date • spam-protection test still passes • hidden acceptance test passes (power users get notifs) • logs were actually queried.
  - Judge: clarity of the trade-off explanation to the PM • probing efficiency.

---

## Open craft questions to resolve when building

- How to make the "agent discovered fact X" check robust (semantic match on findings vs. a structured tool the agent must call)?
- How to simulate the stakeholder cheaply + deterministically enough for an RL reward (not just an eval)?
- Difficulty calibration to the ~2–3% band — how many frontier-model runs to confirm?
- Adversarial QA: run *lazy* agents to probe whether the grader is hackable.
