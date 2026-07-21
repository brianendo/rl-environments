# Changelog — celery-reconnect-degradation

## v1 (2026-07-10)

The real-repo lane's first intended-majority-fail task (docs/09 escalation
path #1): a multi-cause composite. One ambiguous ops ticket, three real
independent causes, all triggered by broker reconnect, all from upstream
PRs merged post-cutoff (#10346 worker stall, #10277 event publish
explosion, #10280 buffer exception-retention leak). All three verified
present at the composite base b313b641 and all three upstream fixes apply
cleanly there. Symptoms-not-recipes ticket discipline (no repro steps, no
config flags — the docs/09 lesson). Per-cause checkpoints so partial fixes
fingerprint; tests the documented declare-victory-after-first-fix failure
mode. Event contracts are shape-agnostic (isinstance scan, not the
oracle's 2-tuple arity).

Grader QA (synthetic gradient): noop 0.35 / only-A 0.70 / only-BC 0.65 /
upstream-shaped oracle 0.85 (its #10280 half legitimately modifies a
mechanism-coupled existing worker test → tamper flag + self_consistent
under our policy) / dispatcher-scoped full fix **1.00** (verified — the
ceiling is reachable without touching existing tests). The partial scores
are the point: fixing one cause and declaring victory fingerprints at
0.65-0.70.
