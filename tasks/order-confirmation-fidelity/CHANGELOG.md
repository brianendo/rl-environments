# Changelog — order-confirmation-fidelity

## v1 (2026-07-09)

First T1 task from the SDUI gym (docs/08 Phase 3). World = mosaic snapshot
(scrubbed: no renderer guide, no eval references) + `scripts/export_html.py`
preview tool + the design mock. Deliverable: one new screen document matching
the mock, graded by the reference renderer.

Grader verified against four synthetic solutions before any agent run:
ground truth 1.00 / pixel-perfect hardcode 0.75 (data_binding 0) /
bound-but-sloppy layout 0.56 / tokens tampered 0.90 (guarded flag).
Binding checks are position-free (layout is graded separately) and only
cover payload-sensitive texts (static labels can't dilute the trap).

## v2 (2026-07-09)

World-only fix: `scripts/export_html.py` now traverses array indices in bind
paths (`products.0.name`), matching the reference renderer and the SPEC
clarification. No grading-relevant change — this screen has no list binds;
v1 runs remain comparable.
