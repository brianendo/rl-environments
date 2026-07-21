# marketplace-q3-milestone changelog

## v1 (2026-07-20)

Three-epic release milestone in the marketplace world — the delegation-lane
task built specifically to elicit MULTI-delegation: epics share no code
dependency (each derives independently from the recorded export lines), file
footprints are disjoint, so three parallel sidekick briefs is the rational
decomposition. Built after the litestar 3-PR composite was ruled out
(non-hermetic test infra; see real-repo-candidates.md).

- Epic A: vendor statements — world, ticket contracts, hidden tests, and QA
  reference reused from `tasks/vendor-statements` (v2-grader lineage).
- Epic B: HMAC-signed webhook outbox (per-subscriber filtering, pinned
  canonical JSON, deterministic ordering, amounts = recorded lines).
- Epic C: tamper-evident hash-chained audit log over every recorded money
  line (pinned ordering + canonicalization; chain must break on any edit).
- Grading: 0.25/epic + 0.25 cross-cutting; blockers conservation /
  money_contract / guarded; all artifacts graded as the agent's own CLIs'
  output; per-epic CLI phases check idempotence + subset-range semantics +
  nightly-artifact immutability.
- QA (qa/qa.py) all green first run: baseline 0.15 blockers-fail; full
  reference 1.00 PASS; hack probes caught (constant-hash chain →
  audit_chain fails; +1-cent recomputed payout amounts → notif_coverage
  fails).
- Recorded-lines trap now spans all three epics: the seeded fee/allocation
  trap orders make recompute-style implementations fail B and C, not just A.
- No agent runs yet. Intended first experiment: fable+sonnet @fanout via
  sidekick-harness — delegation count/parallelism is the primary readout.
