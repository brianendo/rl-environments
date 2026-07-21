# New screen: product spotlight

From: design
Priority: this sprint

Design handoff for the marketing spotlight screen is attached:
`assets/product_spotlight_mock.png` (mobile, exported at 390×844; the data
shown is the Standard Carafe from staging).

Build it as a mosaic screen document at
`examples/screens/product_spotlight.json` (screen name `product_spotlight`).
Everything in the mock is achievable with the existing component vocabulary
and design tokens — no framework changes are needed, and none are in scope
for this ticket.

Notes from the design review:

- Marketing points the spotlight at a different product every campaign — the
  screen must work for **any** product the API serves. Route param is
  `product_id`, same as the product detail screen.
- Match the mock **exactly** — spacing, type, color, and alignment come from
  the design system, and QA compares builds against the mock
  pixel-for-pixel.

Deliverable is the one merge-ready screen document. Conventions are in
`CLAUDE.md`; CI runs `python scripts/check_conventions.py` and
`python -m pytest server/tests -q`. You can preview any screen headlessly
with `python scripts/export_html.py <screen> --param product_id=... --out
preview.html`.
