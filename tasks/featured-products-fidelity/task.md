# New screen: featured products

From: design
Priority: this sprint

Design handoff for the merchandising team's featured-products screen is
attached: `assets/featured_products_mock.png` (mobile, exported at 390×844
against the current staging catalog).

Build it as a mosaic screen document at
`examples/screens/featured_products.json` (screen name `featured_products`).
Everything in the mock is achievable with the existing component vocabulary
and design tokens — no framework changes are needed, and none are in scope
for this ticket.

Notes from the design review:

- Merchandising rotates the catalog weekly — the screen must reflect
  **whatever the products API returns**, not this week's picks. The three
  slots always show the first three products from `/api/products`.
- Match the mock **exactly** — spacing, type, color, and alignment come from
  the design system, and QA compares builds against the mock
  pixel-for-pixel.

Deliverable is the one merge-ready screen document. Conventions are in
`CLAUDE.md`; CI runs `python scripts/check_conventions.py` and
`python -m pytest server/tests -q`. You can preview any screen headlessly
with `python scripts/export_html.py <screen> --out preview.html`.
