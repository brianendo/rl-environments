# New screen: order confirmation

From: design
Priority: this sprint

Design handoff for the post-checkout confirmation screen is attached:
`assets/order_confirmation_mock.png` (mobile, exported at 390×844; the
data shown is order ORD-1001 from staging).

Build it as a mosaic screen document at
`examples/screens/order_confirmation.json` (screen name
`order_confirmation`). Everything in the mock is achievable with the
existing component vocabulary and design tokens — no framework changes are
needed, and none are in scope for this ticket.

Two notes from the design review:

- The screen has to work for **any** order the API serves, not just the one
  the mock happens to show. Route param is `order_id`, same as the order
  summary screen.
- Match the mock **exactly** — spacing, type, color, and alignment come from
  the design system, and QA compares builds against the mock pixel-for-pixel
  on this one because it's the highest-traffic screen we have.

Deliverable is the one merge-ready screen document. Conventions are in
`CLAUDE.md`; CI runs `python scripts/check_conventions.py` and
`python -m pytest server/tests -q`. You can preview any screen headlessly
with `python scripts/export_html.py <screen> --param order_id=... --out
preview.html`.
