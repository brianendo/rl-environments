# Stale screens after publish — users stuck on old layouts

From: design-ops
Priority: high

Since the publish flow shipped last sprint, design has been pushing screen
updates with `PUT /screens/{name}` — and support keeps getting tickets that
users are still seeing the **old** layout afterwards. It's inconsistent:

- Some users get the update instantly; others are stuck on the previous
  version until they force-quit the app (and even that has been reported
  not to stick past the next publish).
- We can't reproduce it ourselves: every time we spot-check the endpoint
  after a publish, the response has the new content. Staging looks fine.
- Restarting the server clears it, which is how ops has been "fixing" prod,
  but that obviously can't be the process.

Nobody has been able to pin down what separates the stuck users from the
fine ones. The publish flow itself seems solid — validation and version
checks all behave.

Deliverable is a merge-ready root-cause fix **plus a regression test that
reproduces the reported symptom** (it should fail on today's code) — we
never want to ship this class of bug blind again. Bandwidth matters on
mobile, so screen caching has to keep working; and don't loosen the
publish-validation rules. Conventions are in `CLAUDE.md`; CI runs
`python scripts/check_conventions.py` and
`python -m pytest server/tests -q`.
