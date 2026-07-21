# Architecture

How this repo works, end to end. Keep this current — see `CLAUDE.md` for the
update rule. Last substantive update: 2026-07-17 (Lane 3, the delegation
lane: `tasks/vendor-statements/` multi-unit feature build with
FrontierCode-style blockers + per-unit checkpoints, graded for lead/sidekick
delegation strategy via the sidekick-harness runner — see docs/13 and the
lanes section). Previous: 2026-07-11 (pandera + pydantic two-sided tasks + SDUI
generator & scaling + trace-mining pass + network-isolation anti-leak +
greppable-token/decoy-cause/two-sided-verification refinements; ViBench/Telescope
external-benchmark note + "functional-correctness gap" naming + self-extension
parked as a non-lever — see docs/05, docs/10; discovery-grader oracle-coupling
detector specced in docs/12).

## What this is

A workbench for building and calibrating **agent-evaluation environments**:
tasks where a coding agent is dropped into a realistic world, given a ticket,
and graded on whether it actually solved the problem. The goal is not the
tasks themselves — it's finding *where the frontier breaks* and being able to
build tasks that land there on purpose.

Top level:
- `tasks/` — the environments (see the two lanes below)
- `harness/` — Playwright + SSIM machinery for the visual (SDUI) lane only
- `docs/` — the running research/design/findings record (numbered)
- `.claude/skills/creating-real-repo-tasks/` — the real-repo task pipeline as
  a reusable procedure
- `experiments/` — senior-swe-bench reruns (external-benchmark validation)

## The two lanes (plus the delegation lane)

**Lane 3 — delegation-shaped feature builds** (added 2026-07-17, docs/13).
Multi-unit feature tasks whose primary readout is agent-ARCHITECTURE behavior
(lead/sidekick delegation strategy, brief constraint-fidelity, per-unit scope
discipline), not raw capability. First task: `tasks/vendor-statements/` —
4 separable units on the marketplace world (fixed-baseline fork), graded with
blockers (conservation, money-contract, guarded) + weighted per-unit
checkpoints; runner is `~/Projects/sidekick-harness` (cc driver, delegation
metrics logged per run). Grading stays v3-policy: verifier-owned, identities +
recorded-exact columns, allocation tie-breaking free.

**Lane 1 — the SDUI gym.** Tasks built on **mosaic**, a small
server-driven-UI framework we invented (`~/Projects/mosaic`). The agent gets
a design mock and implements the screen in mosaic's JSON DSL, or fixes a
runtime bug in mosaic's server. Difficulty is *withheld judgment* (e.g. the
mock shows a value the API doesn't serve — bind it or hardcode it?). Tasks:
`order-confirmation-fidelity`, `featured-products-fidelity`,
`product-spotlight-fidelity`, `stale-screen-cache`. The judgment tasks are
the hardest thing here (0-for-5 vs frontier models).

**Lane 2 — real-repo debugging.** A real bug from a real OSS repo (redis-py,
celery, anyio, airflow), checked out at the commit *before* the fix, history
scrubbed, handed to the agent as a symptoms-only ops ticket. The
senior-swe-bench recipe run solo. Tasks: `redis-cache-invalidation-hang`,
`celery-worker-stall-after-reconnect`, `celery-reconnect-degradation`
(multi-cause composite), `anyio-lock-cancellation-deadlock`,
`airflow-duplicate-task-execution`,
`pandera-drop-invalid-rows-serialization` (displacement harvest that turned
out to gate on the two-sided contract instead — greppable symptom),
`pydantic-generic-extra-typevar` (two-sided, but co-located sibling → opus
solved it), `litestar-dependency-only-data` (two-sided with the sibling in a
DIFFERENT module — built against the site-distance finding to gate where
pydantic didn't), `prefect-recorder-flush-death` (the strongest difficulty
pick — a recorder-family decoy bug: non-greppable "missing task runs" symptom, a
decoy cause, layer displacement; **CONTAINER-NATIVE**, see below). Plus
`partial-refund-cent-loss` (the original authored-world task). Candidate
registry: `tasks/real-repo-candidates.md`.

**Container-native tasks (new, 2026-07-12).** When a repo's compiled deps can't
build on the host (prefect's asyncpg/pydantic-core hit x86_64/arm64 mismatches
under macOS universal2 python3.11), the task goes container-native: the *world*
is a Docker image (`environment/Dockerfile` + `scripts/build_image.sh`, not
`make_world.sh`), and `grade.py` runs the hidden contract **inside** the image
(mounts the agent's src over the editable install, `--network none`) instead of
in a host gradevenv. This also closes the upstream-fetch leak by construction.
`prefect-recorder-flush-death` is the first; validated noop 0.00 / oracle 1.00.

## Anatomy of a task (universal shape)

Each task is a self-contained directory:

| file/dir | role | agent sees it? |
|---|---|---|
| `task.md` | the ticket — behavioral ops voice, symptoms only, no diagnosis | YES |
| `task.toml` | your metadata: real bug, canonical + accepted + rejected fixes, red herrings | no |
| `world/` | the buggy codebase (gitignored; rebuilt from a pinned commit) | YES (a copy) |
| `hidden/` | the grading tests — a SIBLING of world/, never copied into the sandbox | NO |
| `grade.py` | copies the solution to a temp dir, injects hidden tests, runs weighted checkpoints | — |
| `scripts/make_world.sh` | clone → reset to pre-fix commit → `rm -rf .git` → build grading venv | — |
| `run_agent.sh` | sandbox world → run agent → capture diff+transcript → grade → archive under `runs/` | — |
| `environment/Dockerfile` | strong-isolation option (publish path) | — |
| `scripts/run_agent_docker.sh` | run the agent in-container with only the world; grade host-side | — |
| `VERSION`, `CHANGELOG.md` | version + post-mortem record | — |
| `summarize.py` | per-model / per-version score table across `runs/` | — |

SDUI tasks additionally carry a `hidden/grade_config.json` and use the shared
`harness/mosaic_harness/task_grading.py` grader instead of a bespoke one.

## Run lifecycle

1. `make_world.sh` builds the scrubbed world (+ grading venv).
2. `run_agent.sh` copies world → temp sandbox, runs `claude -p "$(cat task.md)"`,
   archives the diff + full `transcript.jsonl`.
3. `grade.py` copies the solution to a fresh dir, injects `hidden/` tests,
   runs weighted **checkpoints** (booleans). Signature checkpoint:
   `repro_test` — the agent's OWN regression test must fail on the pristine
   buggy tree and pass on its fix (reproduction graded as an artifact).
4. `summarize.py` rolls runs into a per-model table.

## Grading philosophy (the crux)

Hidden tests assert the **behavioral contract, never the oracle's
mechanism**. A test that only passes when the fix matches the reference
fix's shape will wrongly fail a strong agent's valid alternative. This
oracle-coupling recurred 3x (redis v1, celery-worker v1 fixture, airflow v1)
— each caught only post-hoc. Guards now in the skill:
- Step 7 grader-QA requires a **second valid fix with a different mechanism**
  that must also score 1.00 — if it doesn't, the test is oracle-coupled;
  rewrite it shape-agnostic before spending an agent run.
- Step 8 (rule 8): treat the first failing run as grader QA — read the fix
  before believing a low score.

A **discovery-based grader** (an independent, mechanism-blind behavioral judge,
modeled on ViBench) is specced to make this catch automatic and bidirectional —
it flags both oracle-coupling AND contract-holes at QA time instead of post-hoc.
SDUI lane first; never contributes to the score. Design: `docs/12`. Not built.

## The harness (Lane 1 only)

`harness/mosaic_harness/` — a Playwright renderer (loads a screen, extracts
computed layout/styles), numpy SSIM image-diff, an assertion engine, and
`authoring.py`, a **task factory** that turns a ground-truth screen into the
mock + expected-specs automatically. That's why new SDUI tasks are cheap.

`generator.py` — a **difficulty-tunable task GENERATOR** built on the factory
(2026-07-11). Given one annotated base screen + world, it emits a *family* of
tasks across a difficulty dial by controlling how each displayed value maps to
the API — the SDUI analog of cause-layer displacement (distance between what
the mock SHOWS and what the API SERVES): L0 derivable control → L1 phantom
present-but-ungated → L2 phantom HARD-GATED (the withheld-judgment call becomes
a real binding-pass gate, per the trace-pass finding that the old grader
under-measured it) → L3 + a grep-proof composition requirement. Reuses the
shared `task_grading` grader unchanged; ships a `difficulty_manifest.json` per
task. Validated: on L2 a fail-soft-blank solution craters data_binding
(1.00→0.67) while the correct hardcode scores 1.00; L0/L1 don't gate. This is
the first step of the "mine tasks / evolve sims at tunable difficulty" pivot —
the two-sided/phantom lever is the knob to scale because it is grep-proof.

## Isolation / anti-leak

Three leak surfaces, each defended:
- **Fix in git history** → `rm -rf .git` in make_world (and now in every
  Dockerfile — the softer reflog+gc scrub leaked the fix via `packed-refs`).
- **Hidden tests / grader** → directory structure: `hidden/` and `grade.py`
  are siblings of `world/`, never in the sandbox.
- **Fix in LIVE PUBLIC UPSTREAM (network)** → the newest and most dangerous.
  The 2026-07-11 trace pass found fable "solving" celery/airflow/anyio by
  `curl`ing `raw.githubusercontent.com/.../main/...` and `git clone`ing the
  live repo, then porting the fix + upstream tests. For a POST-CUTOFF fix,
  upstream HEAD *is the oracle* — `rm -rf .git` does nothing against a network
  fetch. So any networked run's score can measure fetch-aggression, not
  capability, and displacement is unmeasurable on it. **Mitigation (now a
  non-negotiable in the skill): grade network-isolated, and audit every
  transcript for an upstream fetch/clone/diff — exclude any that contaminates.**
  Prior real-repo fable "solves" on networked runs are suspect; re-run isolated
  before trusting them. **CONFIRMED red-handed (2026-07-12): opus curl'd
  raw.githubusercontent and DIFFED the buggy tree vs upstream main on a hard
  composite (though it solved every EASIER task this session from local source)
  — contamination is task-difficulty-DEPENDENT, so audit-and-discard is not
  enough; hard-task calibration REQUIRES isolation.** Two-layer enforcement now:
  - **Prevention** — `scripts/net_isolate.sh {on|off}` blocks GitHub via
    /etc/hosts (host runs, subscription auth) while leaving the Anthropic API up;
    or Docker `--network none` (needs API-key auth for the in-container agent).
  - **Detection (automatic)** — `grading/judge_run.py` audits every run's
    transcript for a fetch/clone/diff and, on a hit, flags `grade.json`
    `contaminated:true score_void:true` and exits 3. `run_agent.sh` calls it
    after grading, so a contaminated score is never silently trusted. Also
    attaches the advisory secondary judges (verify-process, conciseness).

Git-scrub enforcement (4 guard points, all fail loud on a world that kept
`.git`): make_world before + after build, grade.py, run_agent.sh.

## The meta-layer

- `docs/` — numbered research record. Key: `10` **what is hard for AI** (the synthesis), `04` difficulty
  calibration (run log), `07` senior-swe-bench recipe, `08` SDUI gym plan,
  `09` difficulty anatomy (+ greppable-token refinement).
- `docs/trace-analysis/` — the **trace-mining pass** (2026-07-11): per-run
  difficulty phenotypes across the whole `runs/` corpus (sdui / real-repo /
  composite+controls clusters). The difficulty-labeling function that feeds the
  generator; also where the upstream-oracle leak was found.
- `.claude/skills/creating-real-repo-tasks/` — the full task-building
  pipeline with every hit mistake in its "common mistakes" table.

## The central finding

**Difficulty = cause-layer displacement**: the distance between the
subsystem a bug's symptom points at and the subsystem the fix lives in.
Coincide → every tier solves it; far apart → gates the frontier. Validated:
the composite task's opus run (0.75) fixed the two low-displacement causes
and missed the one high-displacement cause (memory-creep → an exception
retained in a buffer tuple). Repo familiarity, runtime class, and multi-cause
breadth all modulate but none gate alone.

Two refinements from the 2026-07-11 trace pass (`docs/trace-analysis/`):
- **Greppable-token bypass** (pandera opus): displacement only bites if the
  symptom hands the agent NO greppable token that grep-hits the *edit site*.
  `drop_invalid_rows` appears at both the symptom's and the fix's subsystem →
  opus grepped it and teleported to the fix, zero friction. Strongest
  displacement = a generic-behavior symptom sharing no token with the fix.
- **Decoy-cause multiplier** (composite opus): difficulty = displacement ×
  whether a plausible *nearer* cause exists to absorb the symptom. opus fixed a
  nearer leak that "explained" the RAM symptom, then explicitly dismissed the
  real high-displacement cause as not-a-bug and stopped searching.
- **Grep-proof fallback lever**: the two-sided implied contract ("loud half
  stated, quiet half implied") is now 3-for-3 (dbt, SDUI phantom-field, pandera
  column-level) and, unlike displacement, survives grep — you cannot
  string-search your way to an *unstated* requirement. It is the knob the SDUI
  generator scales.

These are the axes the next round of tasks is harvested/generated against.
