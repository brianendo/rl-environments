# mosaic_harness — SDUI verification harness

Phase 2 of `docs/08-sdui-gym-plan.md`: headless render → layout extraction →
deterministic assertions + SSIM. Task graders (per-task `grade.py`) call this
and map the raw report onto checkpoint weights; the harness never scores.

## Setup

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest tests -q
```

## Usage

```bash
.venv/bin/python -m mosaic_harness.verify \
  --url http://localhost:5173/screen/settings \
  --expected expected/settings.json \
  --mock mocks/settings.png \
  --screenshot out/render.png --out out/report.json
```

Report: `render_ok`, per-check `{id, ok, detail}`, `checks_passed/total`,
`ssim` (if `--mock`). A renderer that never signals ready yields
`render_ok: false` with zero passed checks — hung ≠ crash.

## The instrumentation contract (what a renderer must expose)

- Wrapper element: `data-m-screen="<name>"`, and `data-m-ready="true"` set
  only after tokens + screen + data are fully resolved and rendered.
- Every DSL node element: `data-m-path` (index path from root: root = `"0"`,
  its third child = `"0.2"`, that row's button = `"0.2.1"`) and `data-m-type`.

See `tests/fixtures/settings_good.html` for a complete hand-written example
(it's the reference render of mosaic's settings screen).

## Expected-spec format

```json
{
  "viewport": {"width": 390, "height": 700},
  "checks": [
    {"path": "0.0", "type": "text",
     "styles": {"fontSize": 24, "fontWeight": 700, "color": "#22221E"},
     "rect": {"height": 29}, "tolerance": 1},
    {"kind": "gap", "a": "0.2", "b": "0.3", "axis": "y", "value": 8},
    {"kind": "same", "paths": ["0.2", "0.3"], "prop": "width"}
  ]
}
```

Style values compare by kind: colors (hex or `rgb()`), numbers (`24` vs
`"24px"`, tolerance ±0.5 default), everything else exact string. Rect and
relational checks use ±1px default tolerance. Gradeable style props are the
set extracted in `render.py` (`_EXTRACT_JS`) — extend there to grade more.

## Modules

- `render.py` — Playwright: load, wait for `data-m-ready`, extract node tree
  (rect + computed styles + text), screenshot.
- `expectations.py` — node checks (type/styles/rect/text), relational checks
  (`gap`, `same`), and `present` checks (path-free: match by type + rect, so
  any DSL tree that renders identically passes; omit `rect` for
  position-free content checks).
- `ssim.py` — numpy-only windowed SSIM, deterministic.
- `reference_render.py` — the trusted DSL→HTML renderer (stdlib-only; the
  same file ships into task worlds as `scripts/export_html.py`).
- `authoring.py` — the T1 task factory: ground-truth screen → `mock.png` +
  `expected.json` (fidelity, mock payload) + `expected_texts.json` (binding
  trap: only payload-sensitive texts, position-free, rendered under a
  different payload than the mock).
- `verify.py` — orchestrates render + checks + SSIM; CLI.

## Making a new T1 task

1. Author a ground-truth screen document against the world's tokens/data.
2. `python -m mosaic_harness.authoring --screen-json truth.json --world <dir>
   --param order_id=A --grade-param order_id=B --viewport 390x844 --out-dir out/`
3. Ship `mock.png` into the world, `expected*.json` into `hidden/`, port the
   task's `grade.py` (see `tasks/order-confirmation-fidelity/`).
4. Verify the grader on synthetic solutions (truth / hardcoded / sloppy /
   tampered) before any agent run.
