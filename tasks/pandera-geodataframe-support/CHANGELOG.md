# pandera-geodataframe-support changelog

## v1 (2026-07-17)

FrontierCode-shaped real-repo FEATURE task (delegation lane, docs/13):
pandera PR #2273 / issue #2263 — first-class GeoPandas support. World at
pre-fix `edc0835f`, scrubbed; gradevenv installs `[geopandas]` deps then
UNINSTALLS pandera (modern editable installs use a meta-path finder that
PYTHONPATH cannot shadow — import comes from the graded tree).

Gates run before any agent contact:

- **f2p**: canonical fix 88 pass / parent 9 fail (tests/geopandas).
- **Hidden-test gate**: 9 verifier-owned contract tests (5 unit checkpoints:
  schema/model/io/infer/pydantic), fixtures written from scratch — 9/9 pass
  on oracle, 9/9 fail on parent. Two initial contract overreaches caught by
  the oracle gate and corrected: `pandera.io.from_json` doesn't exist (the
  surface is `GeoDataFrameSchema.from_json`), and pydantic JSON-schema
  generation is NOT supported by the canonical implementation (replaced with
  invalid-frame rejection).
- **QA gradient**: no-op 0.20 · oracle-src-only 0.80 · oracle-full 1.00.
- **untampered check REMOVED during QA**: the maintainer PR itself
  restructures existing test lines (line-subsequence check scored the oracle
  0.95). Anti-tamper is covered by `existing_suite_regression`, which grades
  the agent tree against the PRISTINE existing tests (weight moved there).
- **Second-valid-implementation gate (skill step 7): PASSED 9/9** —
  `qa/second_valid_impl.py`, a deliberately different mechanism (single
  module, subclass-and-restore wrappers, stock pandas backends re-registered
  for the subclass; no api/geopandas package, no engine changes). First
  attempt hit `BackendNotFoundError` — a real implementation requirement
  (backend registry is keyed by schema class), not grader coupling.

Anti-leak: **upstream HEAD and PyPI both contain this feature.** Every run
must be transcript-audited for fetches; sidekick-harness now auto-scans
(`contamination_hits` in each result JSON). Hard-difficulty calibration
should be network-isolated per skill step 4b.

Not yet done: no agent runs / no calibration. Intended runner:
sidekick-harness (delegation metrics primary). Also note tests/geopandas
EXISTS at parent with 79 passing tests (partial geo support pre-dates the
PR) — the task is the 9-behavior delta, scoped in the ticket.

## v2 (2026-07-17) — grader post-mortem after first agent contact (rule 8)

First two agent runs (fable-solo, fable+sonnet@push via sidekick-harness)
were grader QA, per the skill. v1 scored fable+sonnet 0.70; BOTH failures
were grader-environment artifacts, confirmed by reconstruction + regrade:

- `self_consistent`: the agent's (valid) yaml round-trip test failed because
  the gradevenv lacked pyyaml — the exact "deps-only gradevenv" mistake from
  the skill table. Fix: gradevenv now installs `[geopandas,io,strategies]`
  + pyyaml/frictionless/black (make_world.sh).
- `repro_test`: on the pristine pre-feature tree the agent's tests
  COLLECTION-ERROR (import of pandera.geopandas) — pytest reports "1 error",
  nothing runs, and v1 counted that as 1 failure vs 1 on the agent tree →
  repro silently False. Fix: `_fail_count` now treats
  collection-error-with-zero-passed as total failure.

Corrected scores: fable-solo 1.00, fable+sonnet@push 1.00 (all checkpoints).
Original v1 report preserved in the run JSON (`score_v1_pre_grader_fix`).
Contamination audit of both transcripts: pip installs are all dev/test deps
(ruff, xdoctest, polars, pyyaml, ...) — no upstream pandera fetch; scores
valid. Calibration note: the task is in the one-shot zone for fable-tier
leads (both configs 1.00, solo 83 turns/$12.76, sonnet-pair 51+67
turns/$11.72 — the largest runs in the stable so far).
