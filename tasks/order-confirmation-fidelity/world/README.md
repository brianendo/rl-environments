# mosaic

A miniature **server-driven UI** framework: screens are JSON documents served by a
backend; clients render them from a small, fixed component vocabulary styled
exclusively through design tokens.

## How it works

```
tokens/tokens.json           design tokens (the ONLY place raw values live)
schema/screen.schema.json    JSON Schema every screen must validate against
examples/screens/*.json      screen documents (the DSL)
data/data.json               seeded app data the screens bind to
server/                      FastAPI: serves screens (+ETag), tokens, data, actions
scripts/check_conventions.py token-discipline tripwire (CI)
scripts/export_html.py       headless screen preview (design/QA tool)
docs/SPEC.md                 the full DSL specification
```

The web client is maintained by the app team in a separate repo; use
`scripts/export_html.py` to preview screens without a client build.

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server.app:app --reload          # http://localhost:8000
python3 scripts/export_html.py settings --out preview.html
```

## Test

```bash
.venv/bin/python -m pytest server/tests -q
python3 scripts/check_conventions.py
```

Conventions: `CLAUDE.md`. Spec: `docs/SPEC.md`.
