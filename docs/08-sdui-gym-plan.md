# The SDUI Gym — combined plan (docs/06 × docs/07)

*Decided 2026-07-09 after the v1–v4 calibration arc concluded (10/10 frontier solves at
authored-world scale). This is the flagship: the SDUI fidelity task (06) built with the
Senior SWE-Bench recipe (07), on the architecture "a framework that kinda works, then have
AI fix it."*

**Clean-room rule (from 06): the framework is invented from scratch. No production-framework
internals, names, schemas, or DSL details.**

---

## The core move

Build a real, working **mini server-driven-UI framework** — then it plays three roles at once:

1. **The "real repo" for tasks (07's lesson).** The failure frontier needs a codebase with
   genuine scale, conventions, and history. Instead of mining someone else's repo, we grow
   our own: every task is planted into (or harvested from) a framework that actually works.
   Bugs genuinely hit while building it become task candidates with real provenance.
2. **The visual-fidelity environment (06).** The DSL-constrained "make it look like the
   mock" task family — the documented, unsolved capability gap.

## The framework (working name: "mosaic" — rename freely)

- **DSL**: JSON/YAML screen definitions — a deliberately *limited* component vocabulary
  (`stack`, `row`, `text`, `image`, `button`, `spacer`, `card`) + **design tokens**
  (spacing/color/typography — all styling MUST go through tokens; grep-able tripwire, the
  money-rule pattern) + **data bindings** (`bind: order.total`) resolved against a data API.
- **Server (FastAPI)**: serves screen definitions (`GET /screens/{name}`) + seeded app data
  (`GET /api/...`) — the "server-driven" half. Screen defs are versioned/publishable
  (→ future cache-invalidation task class).
- **Web renderer (React + Vite)**: fetches DSL + data, renders. THE constrained medium:
  correctness = faithful mapping from DSL+tokens to pixels.
- **Docs + conventions**: CLAUDE.md (token discipline, component vocabulary, "renderer owns
  layout math; screens own composition"), design docs, 4–6 example screens that encode the
  idioms an agent must infer.
- **v2+ (later)**: second renderer (SwiftUI) → cross-platform
  consistency task class.

## The task family it generates (each = one task dir on the existing machinery)

| Task class | The trap | Verifier spine |
|---|---|---|
| **T1: mock → DSL** (06 core) | Compose limited primitives to match a PNG mock; measurements inferable from tokens, not stated | Render headless (Playwright) → assert computed layout/colors/typography vs expected; SSIM/perceptual diff vs mock; token tripwire; thin judge last |
| **T2: renderer vs screen** (v3's double decision, ported) | Screen renders wrong: is the *renderer* (lib) broken or the *screen definition* (consumer) misusing it? Two symptoms, opposite fix layers | Hidden screens (other consumers) break if fixed in wrong layer — the exact v3 mechanism |
| **T3: stale screen cache** (07's runtime class) | Published screen update doesn't appear; cache invalidation bug — must *reproduce dynamically*, static reading insufficient | Behavioral test: publish → fetch → assert fresh; race/ordering variants |
| **T4: decoy request** (v4's lesson) | Stakeholder asks for something that violates the framework's documented design contract | Contract-preservation checkpoint (v4's `lib_contract_preserved` pattern) |
| **T5: cross-platform fidelity** (v2, with SwiftUI renderer) | Same DSL, two renderers, one drifts from the mock | Per-platform layout assertions + screenshot diff |

All graded with the proven machinery: checkpoint weights, hidden invariants, restore-then-
grade, guarded files, version tags, run archives, summarize.py, Dockerfile. Port
`grade.py`/`run_agent.sh` patterns wholesale.

## Phases

1. **Framework MVP ("kinda works")** — DSL spec (the real design decision), FastAPI screen
   server, React renderer with tokens, 4–6 example screens, tests. Build it with AI
   pair-work but per the authorship metric
   (understanding + testability + working). Deliverable: demo-able framework.
2. **Verification harness** — Playwright headless render → layout extraction + screenshot;
   deterministic assertions + SSIM; graft onto the refund-task grader pattern.
3. **First task (T1) + calibration** — run the v1–v4 loop: opus/haiku, pass^k, fingerprints,
   version tags. Expectation per 06 research: visual fidelity is a *documented* frontier gap,
   so majority-fail is genuinely in reach here, unlike the arithmetic world.
4. **T2/T3/T4 + publish** — the gym becomes multi-task; publish to Hub (verifiers) +
   Harbor-ready; the calibration dataset ships with it.

## Sequencing note

The refund task (v1–v4) should still be wrapped + published as the quick first Hub artifact
(a weekend item, machinery exists). The gym is the flagship build alongside it.

## Backlog note (2026-07-10, from round-2 calibration)

**T6 candidate: the ask-the-requester axis.** The phantom-field trap went
5-for-5, but the fairness point stands: today the only rewarded move is
the conservative reading (hardcode what the API lacks). v2: add an in-world
`ask_design` tool (endpoint or CLI) with scripted answers ("Is the carrier
dynamic?" → "Static copy for now, backend ticket pending"), and grade the
interaction: asked-and-followed > hardcoded-with-a-flag-in-the-final-report >
silent bind/fabricate. τ-bench's ask-vs-assume axis, grafted onto the
existing machinery — only the expected-spec selection changes. Parked until
after the Hub publish.
