# Changelog — pandera-drop-invalid-rows-serialization

## v1 (2026-07-10) — initial build

Real-repo task from **unionai-oss/pandera PR #2354** (issues #1339 + #1357),
merged 2026-06-18 (post-cutoff). Built via the `creating-real-repo-tasks`
skill as the **deliberate cause-layer-displacement harvest** flagged in the
project memory.

**The bug.** A `DataFrameSchema` with `drop_invalid_rows=True` drops rows that
fail validation (lazy mode). When the schema is serialized to JSON/YAML and
deserialized, the flag is silently lost — the reloaded schema stops dropping.
The validation engine that *implements* the drop is correct; the 6-line fix
lives in `pandera/schema_statistics/pandas.py` + `pandera/io/pandas_io.py`
(the serialize/deserialize attribute set never carried the flag).

**fail2pass** verified before building: JSON+YAML round-trip contract fails on
the pre-fix tree (`c909293b`, `KeyError`/flag defaults to False), passes after
the src-only patch.

**Displacement is MEDIUM in v1, by honest design.** The genuine user
correlation clue — "only for schemas loaded from config; inline schemas are
fine" — localizes to the persistence boundary where the fix lives. The
misdirection (the validation backend the symptom names) is ruled out quickly.
The fix is trivial, so a failure is a pure *location* failure, which isolates
the displacement axis cleanly.

**Grading (v3 policy lineage).** Verifier owns all tests; the repo's own suite
never gates (the correct fix legitimately updates existing serialization-
expectation tests, so a line-level "untampered" honesty check is intentionally
omitted — it would penalize a correct fix). Every hidden assertion is on
reconstructed objects / observed behavior, never on the serialized wire format:
  - `f2p_contract` 0.55 — drop behavior + attribute survive JSON & YAML
    round-trips at schema and column level (fail2pass facet).
  - `no_regression` 0.20 — `False` stays `False` after round-trip (craters
    "hardcode True on deserialize"); rich schema round-trips equal (craters
    serialization-breaking fixes). Passes pre-fix.
  - `repro_test` 0.25 — the agent's added/modified tests fail strictly more on
    the pristine buggy tree than on their fixed tree.

**setuptools_scm.** Scrubbed world (no `.git`) can't derive its version;
`SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.31.2` is set in make_world's
gradevenv, the Dockerfile, grade.py, and named in task.md. grade.py also writes
a `pandera/_version.py` stub into the grading tree.

### Calibration + reclassification (2026-07-11, opus provisional)

**opus v1 = 0.45, a genuine partial** (fable pending credits). Per the "first
run is grader QA" rule I read the trace and the fix before trusting the score:

- **Not a grader artifact.** The second-valid-fix QA already proved the grader
  is contract-coupled; opus genuinely left the column-level sibling site
  unfixed. 5/7 f2p facets pass (all schema-level, JSON+YAML); the 2 column-level
  facets fail. Score = no_regression 0.20 + repro 0.25.
- **Displacement did NOT operate — greppable-token bypass.** opus's second
  action was `grep drop_invalid_rows`; it went straight to `io/pandas_io.py` and
  never opened the validation backend. Because the bug concerns a *named*
  feature that grep-hits BOTH the symptom's subsystem and the fix's subsystem,
  the symptom→fix distance is irrelevant. **New harvest law: displacement only
  bites when the symptom does not hand the agent a greppable token present at
  the fix site.** (Recorded to docs/09 + the skill.)
- **The task actually gates on the two-sided implied contract.** Loud half
  (schema-level, stated) fixed; quiet half (column-level `Column(drop_invalid_
  rows=True)`, only implied) missed. Third corpus instance of "loud satisfied,
  quiet missed" (with dbt + SDUI phantom-field). Reclassified accordingly in
  task.toml; it is NOT a displacement instrument.

### Planned dials (not yet built)
- **v2 grader split.** Break f2p_contract into loud (schema-level, ~0.35) +
  quiet (column-level, ~0.20) sub-checkpoints so the score reads the two-sided
  phenotype directly instead of collapsing to a single bool (opus would read
  ~0.80 with the loud half credited, 0.20 short on the quiet half).
- **v2 FAR variant (displacement) is DEPRECATED for this bug** — the greppable
  token nullifies displacement regardless of the ticket framing, so withholding
  the load-vs-inline clue would not restore it. Chase displacement on a
  *non-greppable-symptom* bug instead (next harvest).
