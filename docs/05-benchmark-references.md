# Benchmark Reference Library — where frontier models still fail

*Compiled 2026-07-09. Companion to docs/04 (difficulty calibration). Purpose: a permanent
reference list of hard benchmarks + repos, and a methodology for finding eng tasks frontier
models can't complete correctly. Numbers move monthly; links are the durable part.*

---

## The reference table

| Benchmark | What it is | Frontier performance (mid-2026) | The lesson for task design |
|---|---|---|---|
| **FrontierSWE** — https://github.com/Proximal-Labs/frontier-swe | 17 ultra-long-horizon tasks (compilers, perf eng, ML research), 20h per task, continuous 0–1 grading | "Most models barely make progress on any task"; Opus often scores 0 on ambitious attempts; ranked mean@5 | Open-ended, no known-correct target = un-one-shottable. Steal: continuous/checkpoint scoring, mean@k |
| **Senior SWE-Bench** (Snorkel, v2026.06) — https://github.com/snorkel-ai/senior-swe-bench-v2026.06 + https://senior-swe-bench.snorkel.ai | 100 long-horizon tasks from real PRs across 12 production repos (50 public / 50 private); under-specified instructions, runtime-investigation bugs, convention adherence. Runs in Harbor; scored by a **taste judge** + a **validation agent** that writes behavioral tests adapted to each solution (expert-designed recipes the agent never sees), calibrated on a senior-SWE expert network. Reward-hacked runs removed. Metric: "tasteful solve rate" | Top frontier models fail **>75%** of tasks | THE closest benchmark to this project — same difficulty axes we derived (underspecification, runtime investigation, conventions) proven to produce majority-fail on real repos. Steal: taste judging + solution-adapted validation agent |
| **ViBench** (Replit) — https://github.com/ViBench/vibench-public | Vibe-coding benchmark: agent builds a whole app **from scratch** from a plain-English PRD (harvested from anonymized Replit prod traces) — chooses its own stack/routes/schema. Graded by a **discovery-based eval agent**: given NL test plans, it drives Playwright in a notebook loop, progressively discovering the app's locators/structure (it can't hard-code them) and asserting feature-level behavior. Variants: from-scratch, extend-a-reference (Vibe-to-ref), and **extend-your-own-output (Vibe-on-Vibe)** | "Frontier coding-benchmark scores don't always transfer to full app building" (esp. open-weight); **most models get worse extending their own code — errors compound** | The macro-scale twin of our phantom-field trap: agents satisfy local constraints yet fail *what the user sees* (the "functional-correctness gap"). Steal: the discovery-based grader is *structurally* mechanism-agnostic — the antidote to our recurring oracle-coupling. Its Vibe-on-Vibe variant is the self-extension axis we chose NOT to build (see docs/10) |
| **ARC-AGI-3** — https://arcprize.org (paper: arxiv.org/abs/2603.24621) | Interactive turn-based environments with **no instructions, no stated goals, no rules** — agent must infer everything by exploring | Humans 100%; best LLMs **< 1% of human efficiency** (Gemini 3.1: 0.37%, GPT-5.4: 0.26%, Opus 4.6: 0.25%) | The purest proof of our thesis: **withholding the specification** is the strongest difficulty axis that exists. Not length, not code size |
| **SWE-bench Pro** — https://labs.scale.com/leaderboard/swe_bench_pro_public | Contamination-resistant: 1,865 tasks from 41 private/professional repos | ~59% best under standardized scaffolding (vs 80–95% on Verified); under SWE-Agent scaffold GPT-5 23.3%, Opus 4.1 23.1% | Real codebases with conventions + no leaked solutions = 20–35 point drop. Harness matters as much as model |
| **SWE-Lancer** (OpenAI) — https://openai.com/index/swe-lancer/ | 1,400+ real Upwork freelance tasks, $1M total value ($50 bugfixes → $32K features); paid only if the fix passes | Majority of tasks unsolved; models "earn" well under half the pool | Economic grounding: price tasks in dollars; real client specs are naturally underspecified |
| **Terminal-Bench 2.x** — https://www.tbench.ai/leaderboard | Terminal/ops tasks end-to-end | 70–83% for top harnesses — *saturating* | A former "hard" benchmark now nearly solved: well-specified tasks saturate within ~2 years, always |
| **SWE-rebench / SWE-bench-Live** — https://swe-rebench.com, https://swe-bench-live.github.io | Rolling fresh tasks collected after model releases | Materially below Verified scores | Contamination is real; freshness is a difficulty axis (and a maintenance treadmill) |
| **τ-bench / τ²-bench** (Sierra) — https://github.com/sierra-research/tau-bench | Agent + simulated user with hidden intent; DB-state grading | pass^8 < 25% in retail even where pass@1 ≈ 50% | Consistency fails before capability; hidden intent forces ask-vs-assume |
| **TheAgentCompany** (CMU) — https://arxiv.org/abs/2412.14161 | Simulated company: real workplace tasks, NPC colleagues, checkpoint scoring | Best ~30% completion; ~11% on tasks requiring colleague interaction | Communication/coordination is a giant capability hole; checkpoint scoring template |
| **METR RE-Bench / time-horizon studies** — https://metr.org | AI R&D tasks; measures the task duration models complete at 50% reliability | Horizon ≈ hours, doubling ~7 months; humans still win at 8h+ budgets | The **time-horizon heuristic**: pick tasks needing a day+ of *human* judgment-laden work |
| **MLE-bench / PaperBench** (OpenAI) | Kaggle competitions / replicating ML papers end-to-end | Low medal rates; partial replication only | Long-horizon empirical loops (train → measure → iterate) still fail |

**On Cognition:** they don't publish a public benchmark of this type — their public artifacts are
model/eval reports around SWE-1.x and Devin's internal evals (their careers material describes
task-based hiring evals, which is a different thing). For public hard-task references, the table
above is the canon. (DeepTune, Mercor, Mechanize sell environments privately — their "benchmarks"
are the product, not public.)

---

## Field notes: the difficulty target and the reality gap

From Epoch AI's builder interviews ([source](https://epoch.ai/gradient-updates/state-of-rl-envs)):

- **Reward hacking is the #1 named concern.** *"Soundness matters most: high reward must mean the task was actually solved, not hacked."* Models game graders (e.g., checking out future commits).
- **Difficulty calibration:** tasks want **~2–3% pass rates** — not 0% (likely broken/infeasible) or 100% (trivial).
- **Quality at scale:** managing task builders + QC is the hardest part, *not* finding experts.
- **Long-horizon end-to-end** tasks are the growth frontier.

The benchmark-vs-reality gap, beyond the table above:

- **METR randomized controlled trial:** experienced open-source devs were **19–20% *slower*** with AI tools — while *believing* they were ~20% faster. Time went to cleaning up AI output / context-switching. — [METR](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)
- **SWE-bench Verified is saturating + contaminated** (~32% solution-leakage found in one analysis) — hence the move to SWE-bench Pro and rolling-fresh suites. — [tessl.io](https://tessl.io/blog/openai-moves-beyond-swe-bench-verified-as-coding-benchmarks-saturate/)
- **Production reality:** agents miss trade-offs/compliance/ops context, ship **~2.74x more security vulnerabilities**, failures surface **30–90 days later**; code review is now the chokepoint. — [VentureBeat](https://venturebeat.com/ai/why-ai-coding-agents-arent-production-ready-brittle-context-windows-broken)

**Synthesis:** every credible source converges — agents are capable on well-specified verifiable tasks, unreliable on the real-work envelope (investigate, infer tacit context, ask vs assume, consistency, trade-offs, don't break things). No clean environments for it *because it's hard to verify*.

---

## How to find an eng task frontier models can't complete correctly

Six methods, orthogonal and stackable:

1. **Mine your own war stories.** Bugs that took *you* days: misleading first symptom, wrong
   initial hypothesis, fix-site far from symptom-site, a "fixed it" that regressed something
   else. If it fooled a senior engineer for two days, the *shape* (not the specifics) is a
   candidate task. This is the domain-expertise moat — non-engineers can't do this.
2. **Withhold the specification** (the ARC-AGI-3 axis). Same task, remove the repro recipe /
   stated invariant / named endpoint. Our own 4/4→? calibration is this experiment. The
   strongest single dial, per the <1% ARC-AGI-3 numbers.
3. **The METR time-horizon heuristic.** Models complete ~hour-scale well-specified tasks
   reliably; reliability collapses beyond the horizon. Pick work a senior human needs a
   day-plus on *because of judgment, not typing volume*: investigation, migration planning,
   perf work with tradeoffs.
4. **Mine published failure analyses.** SWE-bench Pro error breakdowns, τ-bench's
   assume-vs-ask findings, TheAgentCompany's failure taxonomy (loops, hallucinated shortcuts,
   social failures), Mechanize's "good failure modes" list (docs/02). Design tasks that
   *target* a documented failure category — you're hunting where the misses are known to be.
5. **Score consistency, not just success (pass^k).** A task solved 60% of the time is a
   *failing* task at pass^5 (~8%). If a single run one-shots, run it five times before
   concluding it's too easy.
6. **Adversarial calibration loop** (what we did today). Run a frontier model, read the
   transcript, find the reasoning step it *would have* skipped if the task were meaner,
   amplify that, re-run. The task and the transcripts co-evolve. Mechanize QA phase = this.

Anti-pattern reminder (Mechanize, docs/02): difficulty must never come from information the
agent *couldn't* have known — unfair graders produce false negatives, not capability signal.
Every withheld spec must remain discoverable inside the world.

**7. Cluster your own traces into a difficulty-labeling function** (Replit's *Telescope*, Clio-lineage). Replit's continual-learning writeup formalizes what our `docs/trace-analysis/` pass does by hand: `summarize each failure trajectory → embed the summaries → density-cluster (HDBSCAN) → classify new runs as the distribution shifts`. The payoff is *emergent* phenotypes — failure modes you didn't know to hand-label. This is precisely the difficulty-labeling function the SDUI generator needs; formalizing the trace pass as an embed→cluster pipeline (rather than one-off agent passes) is the scalable version. Their framing worth internalizing: **eval is an improvement loop, not a launch gate** — score → cluster the failures under the score → generate the next task at the difficulty the cluster reveals. Our `generator ↔ trace-pass ↔ grader-QA` is that loop, one level up: it does continual learning on *task difficulty* rather than on *agent capability*.

---

## Repos to keep pinned

- https://github.com/Proximal-Labs/frontier-swe — task structure template (environment/ + tests/ + instruction.md + task.toml)
- https://github.com/PrimeIntellect-ai/verifiers — the env spec we wrap with (phase 2)
- https://github.com/PrimeIntellect-ai/prime-environments — published env examples
- https://github.com/sierra-research/tau-bench — hidden-intent user simulation + DB-state grading
- https://github.com/hud-evals/hud-python — HUD's MCP-based env SDK (alt publishing surface)
- https://github.com/laude-institute/harbor (Harbor) — the eval-harness/task format used by Terminal-Bench, FrontierSWE, and Senior SWE-Bench (containers at scale; `environment/ + tests/ + instruction.md + task.toml` IS the Harbor task format). Second packaging target alongside verifiers: verifiers = RL-training crowd (Prime Intellect), Harbor = eval crowd (Stanford/Laude/Snorkel).
- https://benchmarks.snorkel.ai — **Snorkel Open Benchmarks Grant for Agentic AI**: funding/publication channel for exactly this kind of benchmark work. Also: Snorkel runs a senior-SWE expert network.
