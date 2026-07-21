# The Senior SWE-Bench Recipe — distilled (2026-07-09)

*From studying snorkel-ai/senior-swe-bench-v2026.06 (4 task instructions read:
better-auth-fix-api-key-run, prefect-fix-resolve-race-condition,
paperless-ngx-perf-workflow-queries, gitea-feat-fast-forward-only) + their
methodology post (senior-swe-bench.snorkel.ai/blog/2026-06-16-how-it-works).
This is the proven >75%-frontier-fail recipe; adopt for task #2 / v5.*

---

## 1. Where their difficulty actually comes from

- **Real, large, multi-service codebases** (12 repos: gitea, posthog, prefect, immich,
  turborepo, electric, firezone, plausible, paperless-ngx, teleport, better-auth, harbor).
  Investigation has real search cost; conventions are real.
- **Bug classes that resist static reading** — you cannot solve them by reading code once:
  race conditions ("fires either zero or multiple times under high traffic"), cache
  consistency ("freshly created key sometimes goes missing"), perf/N+1 ("takes ages once
  there are a decent number of workflows"). Requires *runtime investigation*: reproduce,
  instrument, reason about interleavings/scaling.
- **Cross-boundary changes** — PRs selected for crossing service boundaries.
- **Senior provenance** — tasks based on PRs by authors with 100+ commits in that repo.
- **Two issues per report** is common (perf + consistency in the better-auth task).

**Their calibration proof (the number that matters):** with *guided variants* (diagnostic
hints, not solutions) Opus 4.8 / GPT-5.5 solve **85–90%**; unguided, frontier models fail
**>75%**. All but 8% of tasks are solved by at least one agent. Translation: the tasks are
*implementable* — the gap is entirely in **investigation under underspecification**. That's
the sweet spot to aim for: solvable-with-guidance, majority-fail-without.

## 2. Instruction-writing patterns (the voice)

- **Bugs/perf — behavioral user/ops voice.** Symptoms as experienced, never diagnosed:
  "pulling up the workflow list takes ages", "one of the freshly created keys sometimes
  goes missing from later list responses". No file paths, no function names, no repro steps.
- **The goal is a correctness contract, not a patch**: "ensure exactly one parent fire per
  legitimate batch." State the invariant to achieve; never where to achieve it.
- **Features (design-and-build) — precise about behavior, silent about design.** The gitea
  fast-forward task specifies exact behaviors (refuse X with existing error messaging,
  allow Y because it creates no new commit, HTTP 405 on the REST path) but zero
  implementation guidance. Underspecification ≠ vagueness: spec the contract, withhold
  the design.
- **Constraints ride along**: "without introducing behavioral regressions", "without
  altering existing functionality", "merge-ready", "act autonomously / continue until
  resolution", "manage dependencies yourself."
- **Environment note**: repo path (/repo/<name>), Docker container, that's it.

## 3. How they found the bugs — and the streamlined solo pipeline

Their sourcing: **real PRs merged after February 2026** (post-training-cutoff = contamination
resistance by construction), authored by 100+-commit contributors, filtered for
cross-boundary + substantial-investigation changes. Then: Dockerfile resets the repo to the
commit *before* the fix, **deletes remotes + reflog** (fix unrecoverable from history), and
the instruction is written from the issue/symptom in behavioral voice — never from the PR.
QA: oracle patch must pass consistently, no-op must fail consistently, plus LLM checks +
expert review.

**Solo streamlined version (a weekend, not a quarter):**

1. Pick 1–2 mid-size repos you know (or any active OSS repo — avoid their 12 to stay
   differentiated).
2. Harvest candidates with the GitHub CLI — merged fix PRs since a recent cutoff:
   ```
   gh pr list --repo <owner/repo> --state merged --limit 200 \
     --search "merged:>2026-04-01 in:title fix" \
     --json number,title,author,files,body
   ```
   Filter: links an issue with a behavioral report; touches code AND tests; author is a
   core contributor (`gh api repos/<r>/contributors`); diff crosses modules; bug class is
   runtime-flavored (race/cache/perf/ordering — grep titles for those words).
3. For each survivor: clone, `git reset --hard <fix-commit>^`, verify it builds; run the
   PR's new/changed tests → must FAIL at parent, PASS at fix commit (fail2pass check —
   scriptable).
4. Write instruction.md from the ISSUE in behavioral voice (patterns above). Never read
   the PR diff while writing it.
5. Dockerfile: pinned base, toolchain, clone + reset, `git remote remove origin` +
   `git reflog expire --expire=now --all && git gc --prune=now`, baseline commit.
6. Validate: oracle (real fix) passes 3/3, no-op fails 3/3, then run a frontier model 3–5x.

**Existing tooling to borrow instead of hand-rolling:** SWE-bench's open-source collection
scripts, SWE-rebench / SWE-bench-Live continuous-harvest pipelines (papers + code),
SWE-smith (synthetic bug injection at scale — the alternative when real PRs are scarce).

## 4. What we adopt

- **v4 (authored world)**: adopt the instruction voice (behavioral ops complaint, contract
  goal, constraints; no oracle handed over) + prefer runtime-flavored bug classes (the
  decoy + a cache/ordering-style cause beats two static-arithmetic causes).
- **Task #2 / v5 (real-repo)**: run the solo pipeline above on a repo you know well —
  same recipe as the >75%-fail benchmark, one task, done well.
- **Grading**: keep deterministic checkpoints as the spine; add their two ideas later —
  guided-variant calibration (publish both variants; the delta IS the difficulty
  measurement) and a thin taste rubric. A full validation agent is overkill for v1 of ours.
