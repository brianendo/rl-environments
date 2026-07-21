# Changelog — pandera-parser-coercion-order

## v1 (2026-07-12) — initial build

Real-repo task from **unionai-oss/pandera PR #2400** (issue #2047), merged
2026-07-06 (post-cutoff), merged by the pandera creator. Harvested to hit the
**ONLY single-bug cell that has gated opus: UNSTATED × FAR-APART two-sided**
(the pandera #2354 cell, opus 0.45).

**The bug.** A column with a `parsers` that makes data coercible fails
validation with a `DATATYPE_COERCION` error when coercion is on, because
container-level dtype coercion runs *before* the column's parser. Same contract
("parsers run before coercion") across two files:
- LOUD (`backends/pandas/container.py`): schema-level `DataFrameSchema(coerce=True)`
  — the reported case in issue #2047.
- QUIET (`backends/pandas/components.py`): column-level `Column(coerce=True)` and
  parser-output-still-needs-coercion — never named in the issue.

**Two-sidedness note.** The upstream fix is a coupled 2-file refactor (both files
interdependent), so hunk-splitting does NOT cleanly isolate a loud-passing /
quiet-failing partial — the gate hypothesis (an agent fixes the reported
schema-level path and leaves the column-level facet broken) can only be tested
by the opus calibration, not by hunk analysis. fail2pass verified (all facets
fail pre-fix `e8705718`, pass with the full fix). Grader is contract-coupled
(`assert_series_equal` on `validate()` output — inherently mechanism-agnostic).

**Grader.** `f2p_loud` 0.35 (schema-level coerce + output-needs-coercion[schema])
/ `f2p_quiet` 0.30 (column-level coerce + output-needs-coercion[column]) /
`repro_test` 0.20 / `no_regression` 0.15. Gradient validated: noop 0.15 / oracle
0.80. Deps-only **arm64** gradevenv (universal2 python3.11 otherwise pulls x86_64
wheels); setuptools_scm pretend-version + `_version.py` stub; imports the
solution's pandera via PYTHONPATH.

### Calibration — opus v1 = 1.00 (DID NOT GATE)
Local run, host arm64, subscription (no API credits); transcript audited clean.
opus edited ONLY container.py (never components.py) and passed all four facets:
it found a UNIFIED root fix (defer coercion for parser columns at the container)
that covers both the schema-level and column-level cases — what upstream split
across two files. Verified genuine (all facets pass on the one-file fix; repro
buggy_failures=2). Bonus: opus's different mechanism scoring 1.00 confirms the
grader is shape-agnostic (not oracle-coupled to the 2-file split).

**Verdict (docs/09):** UNSTATED × FAR-APART is necessary but STILL not sufficient
— the two sites must be a genuinely INDEPENDENT omission of the same contract
(NO unified fix). pandera #2354 gated because its facets were two separate
allow-lists (no root fix); #2400 didn't because its facets share one root cause
(coercion order) that a single fix covers. pandera #2354 is the rare structure.
fable pending credits.
