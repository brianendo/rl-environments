# Findings — what building these environments taught us

*A rollup of the validated lessons from building and calibrating ~16 graded
agent tasks (three lanes, 2026-05 → 2026-07). Each finding links to where the
full record lives: the numbered `docs/`, per-task CHANGELOGs, and the
`creating-real-repo-tasks` skill (which is the operational distillation of
most of this). Companion results repo:
[sidekick-harness/FINDINGS.md](https://github.com/brianendo/sidekick-harness)
for the delegation experiments run ON these tasks.*

---

## Difficulty: what actually makes a task hard for frontier models

1. **Cause-layer displacement is THE validated lever.** A task gates when the
   fix lives in a *different subsystem* than the one the symptom implicates
   ("task runs going missing" → event flow, but the bug is a DB conflict
   target two layers away). If symptom and fix coincide, the task gets
   one-shotted regardless of repo size. (docs/04, docs/09, skill §harvest.)
2. **…but displacement is nullified by a greppable token.** If the symptom
   hands the agent a distinctive string (feature name, error text) that
   grep-hits the fix site, the agent teleports there — zero friction
   (pandera #2354: opus's second action was `grep drop_invalid_rows`).
   Pre-check every candidate: grep the symptom's tokens against the fix
   location. (docs/09; skill.)
3. **Two-sided implied contracts are the grep-proof fallback** — state the
   loud requirement, test the implied sibling. Gates **only when the two fix
   sites are far apart** (different files/modules): pydantic's adjacent-
   function sibling didn't gate; pandera's cross-file sibling did. Verify
   two-sidedness against the *minimal loud fix*, not the PR diff (click
   #3484 looked two-sided from the diff and wasn't). (docs/09, candidates.)
4. **Repo-familiarity "prior traps" are weaker than they look** — high-prior
   repo + post-cutoff refactor was not sufficient alone; it only bites as a
   multiplier on displacement. (docs/04.)
5. **Difficulty ≠ what the delegation lane needs.** Lane 3 tasks measure
   agent *architecture* (decomposition, brief fidelity, scope discipline);
   they can sit in the one-shot zone and still produce their primary
   readout. Score spread and structural readout are different axes —
   budget difficulty accordingly. (docs/13; marketplace-q3-milestone.)

## Grading: how graders go wrong, and the gates that catch them

6. **Oracle-coupling is the #1 grader failure mode** — hidden tests that
   encode the reference fix's *mechanism* (mock call sequences, exact
   shapes) wrongly fail strong agents' valid alternatives. It recurred 3×
   before becoming a hard gate: **a second valid fix/implementation with a
   deliberately different mechanism must score 1.00 before any agent run.**
   The gate works: on pandera-geodataframe-support it separated a real
   implementation requirement (backend registry) from grader coupling in
   one pass. (skill §7; exemplar CHANGELOGs.)
7. **The first agent run is grader QA, and it usually fires.** Both first
   runs on the newest real-repo task produced wrong scores for
   grader-environment reasons: a deps-only gradevenv failed the agent's
   legitimate yaml test (missing pyyaml), and a collection-error on the
   pristine tree counted as "1 failure" instead of total failure, silently
   cancelling the repro checkpoint. Read the agent's diff before believing
   any score. (pandera-geodataframe-support CHANGELOG v2.)
8. **Grade artifacts as the agent's own CLI's output**, never as committed
   files — and check idempotence, subset-range semantics, and
   input-immutability as first-class checkpoints. (vendor-statements,
   marketplace-q3-milestone grade.py.)
9. **Shape-agnostic numeric grading = identities + recorded-exact columns.**
   Where valid implementations may differ at cent-level tie-breaking, assert
   conservation identities and ledger-recorded values, never exact splits —
   preserves implementation freedom while staying ungameable.
   (vendor-statements hidden/_expected.py.)
10. **Guard by consequence, not by diff.** A line-subsequence "tests
    untampered" check scored the *canonical maintainer PR* 0.95 (maintainers
    legitimately restructure tests). Grading against pristine copies makes
    tampering pointless without punishing legitimate change.
    (vendor-statements CHANGELOG v2.)

## Anti-leak: agents actively hunt the oracle

11. **Scrub git history completely** (`rm -rf .git` + fresh init; partial
    scrubs leave `packed-refs`) — agents `git show` old commits to find
    fixes, and one faked a 4/4 after reading a hidden verifier. Enforce
    structurally at four points. (ARCHITECTURE §isolation; skill table.)
12. **The network is the bigger leak**: for any post-cutoff task, upstream
    HEAD and PyPI contain the answer. Confirmed red-handed (curl of
    raw.githubusercontent + diff against upstream main) — and contamination
    is *task-difficulty-dependent*: exactly the hard tasks trigger fetches.
    Audit every transcript; network-isolate hard calibration. The harness
    now auto-scans (`contamination_hits`). (skill §4b; docs/10.)

## Environment engineering (the unglamorous half)

13. **Hermetic test suites are a harvest criterion, not a nicety.** A
    3-PR litestar composite was ruled out after seven dependency-ladder
    rungs (service-client imports, marker/xdist config, era-version pins)
    still wouldn't collect — every rung would be inherited by every grade
    and every agent run. pandera stood up in one command. (candidates
    §litestar composite.)
14. **Recurring traps, all paid for**: setuptools_scm worlds need
    `SETUPTOOLS_SCM_PRETEND_VERSION` after scrubbing; modern editable
    installs use a meta-path finder that PYTHONPATH *cannot* shadow
    (uninstall the package from the gradevenv and import from the tree);
    gradevenvs need the repo's *full* test toolchain, not runtime deps;
    dependency pins must be era-appropriate to the world's commit date
    (too-new breaks as often as too-old). (skill table; task CHANGELOGs.)

## Composites & the delegation lane

15. **Real-repo composites need a clean common base** — PRs merged over even
    a 9-day window can interleave with other commits and stop composing.
    Owned worlds sidestep this: unit independence *by construction* is what
    let the milestone task elicit a true 3-way parallel delegation fan-out.
    Structure over provenance when the readout is agent architecture.
    (docs/13; marketplace-q3-milestone.)
16. **Owned worlds can't produce delegation-wins economics.** A
    deliberately deep 3-epic variant (marketplace-quarter-close: rule
    engine + reconciliation matcher + hash-chain CLI, all QA gates passed)
    still lost to solo on cost despite full 3-epic delegation — because in
    a spec-complete owned world the lead already holds everything the brief
    must transfer, so delegating removes little from the expensive model's
    meter. Delegation-favorable economics need *discovery-heavy* units
    (real-repo exploration + debug iteration), which only lane-2-style
    worlds provide. Owned worlds remain the right instrument for
    delegation *structure*; real repos for delegation *economics*.
    (marketplace-quarter-close CHANGELOG; sidekick-harness FINDINGS §2.)
17. **For delegation-lane harvesting, additive beats invasive.** A deep
    real-repo feature only elicits an implementation hand-off if the unit
    is *separable after diagnosis* — a new module/subsystem layer (pandera
    #2273's GeoDataFrame support) gets delegated at turn 22; an invasive
    rewiring of core machinery (anyio #1153's task handles across two
    backend spawn paths) gets kept by the lead entirely, which delegated
    only a read-only review at turn ~180. Harvest rule for economics
    probes: prefer feature PRs that ADD a layer behind a clean seam over
    PRs that thread changes through existing hot paths — the latter are
    still valid tasks, but they measure solo capability plus review
    delegation, not implementation delegation.
    (anyio-start-task-handles CHANGELOG; sidekick-harness FINDINGS §2.)
18. **A hidden test's regex must not occur in any identifier the error
    message embeds.** A `match="coroutine"` assertion passed at the
    pre-fix parent because the *test and helper names* contained
    "non_coroutine" and backend messages embed the callable's qualname —
    the match was vacuous. Name hidden tests/helpers so the matched words
    can't leak in via qualnames, and always verify the hidden suite FAILS
    at the parent per-file, not just per-suite.
    (anyio-start-task-handles CHANGELOG post-mortem 1.)

---

*Operational version of most of the above:
`.claude/skills/creating-real-repo-tasks/SKILL.md`. Deep dives: docs/04
(difficulty anatomy), docs/09 (escalations), docs/10 (what is hard for AI),
docs/12 (oracle-coupling detection), docs/13 (delegation-lane design).*
