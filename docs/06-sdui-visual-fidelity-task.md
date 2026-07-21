# Task Idea: SDUI Visual Fidelity — "make it look like the mock" (flagship candidate)

*Captured 2026-07-09 from direct experience: frontier models working with a production
server-driven UI framework (DSL → iOS/Android/web renderers) understand the structure fine but
consistently fail to make the rendered UI look like the expected design. This is a documented,
unsolved capability gap AND unclaimed environment whitespace.*

**Confidentiality rule: the environment is a generic mini-SDUI framework invented from scratch.
No internals, names, schemas, or DSL details from any production framework — clean-room,
inspired by the public concept of server-driven UI only.**

---

## The capability gap (documented, not anecdotal)

2026 research on UI-to-code (Design2Code, UI2Code^N, Widget2Code, UI-Bench) consistently finds:
models are strong at *semantic* screenshot understanding (which components, rough layout) and
weak at **fine-grained layout, color, typography, spacing, and nested structure** — plausible
but not faithful. Classic web Design2Code is saturating (90%+ leaders), but the last-20%
fidelity gap to human experts persists. Matches the firsthand observation exactly.

## Why this is whitespace

Every public benchmark is screenshot → **freeform web HTML/CSS**. Nobody has:

1. **Constrained medium** — express the design through a fixed DSL component vocabulary
   (tacit-conventions axis stacked on visual fidelity; free-form generation skill doesn't
   transfer; the agent must learn the framework's idioms from the repo).
2. **Cross-platform consistency** — one DSL, multiple renderers; "matches the mock on all
   targets" is an extra verifiable dimension.
3. **Real SDUI shape** — the pattern used at Airbnb/Lyft scale; environment authors
   with lived SDUI experience are rare. This is the domain-expertise moat.

## Task sketch (v1 scope)

- **World:** a small invented SDUI framework: JSON/YAML-ish DSL (stack/row/text/image/button/
  spacer + design tokens) + a web renderer (React) that renders the DSL. iOS/Android renderers
  are v2+ (or simulated as a second CSS theme to keep v1 cheap). Repo includes docs, examples,
  and existing screens (the conventions to infer).
- **Prompt:** "Implement this screen in the DSL" + the mock (PNG export a la Figma) + design
  tokens file. Optionally underspecified: some values only derivable from tokens/conventions,
  not stated.
- **Agent loop advantage:** the agent CAN render + screenshot its attempt (playwright headless)
  and self-compare — the UI2Code^N "interactive visual optimization" loop. Whether it *does*
  is part of what's measured (investigate/verify behavior, docs/00 failure cluster).
- **Verifier (hybrid spine, docs/02):**
  - *Deterministic:* render headless → extract computed positions/colors/spacing/typography
    from the render tree → assert against expected values derived from the mock's spec
    (checkpointed: layout / color / typography / spacing / token usage).
  - *Perceptual:* SSIM / CLIP similarity between rendered screenshot and mock, thresholded.
  - *Convention:* DSL must use design tokens (no hardcoded hex/px where tokens exist) —
    grep-able tripwire like the refund task's money rule.
  - *Thin VLM judge:* gestalt only ("would a designer accept this?"), smallest weight.
- **Scoring:** checkpoint-based (TheAgentCompany-style), pass^k for consistency.

## Difficulty dials (from docs/04, applied here)

1. Mock provided as image only (no redlines) — measurements must be inferred.
2. The mock requires *composing* limited DSL primitives non-obviously (no 1:1 component).
3. Token discipline: correct look achieved the wrong way (hardcoded values) scores lower.
4. Cross-platform: v2 adds a second renderer with platform-specific conventions.
5. A11y/responsive checkpoints as additional verifiable dimensions.

## Relation to existing benchmarks (for the README/paper-style writeup)

Design2Code (metrics: CW-SSIM, CLIP, TreeBLEU; 484 pages; mobile variant exists),
UI2Code^N (iterative render-compare-refine), ArtifactsBench (dynamic/animation), UI-Bench.
Differentiators: constrained DSL medium, convention inference, cross-platform target,
checkpointed hybrid grading. See docs/05 for links.

## Sequencing

Ship the refund-task rep first (v3 → verifiers wrap → Hub publish) per the one-rep
discipline. Then this becomes environment #2 — the flagship: unique domain
authority, documented capability gap, novel verification, and directly on-thesis for
labs' vision-UI work.
