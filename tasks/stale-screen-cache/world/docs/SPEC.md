# mosaic DSL — specification (v1)

A screen is one JSON document. The server serves it; any client renders it.

## Screen document

```json
{
  "screen": "order_summary",
  "version": 3,
  "data": { "source": "/api/orders/{order_id}" },
  "root": { "type": "stack", "children": [ ... ] }
}
```

- `screen` — unique name (snake_case).
- `version` — integer, bumped on every published change (drives ETag caching).
- `data.source` — optional API path the client fetches; `{param}` segments come
  from the client's route params. The response becomes the **binding payload**.
- `root` — a single node.

## Components (exactly seven)

| type | children | props |
|---|---|---|
| `stack` | ✅ | `spacing`, `padding`, `align` (`start`\|`center`\|`end`\|`stretch`), `grow` |
| `row` | ✅ | same as stack |
| `card` | ✅ | `padding`, `variant` (`$card.*`), `grow` |
| `text` | — | `value` and/or `bind` (one required), `style` (`$type.*`, required), `format`, `grow` |
| `image` | — | `src` or `bind` (one required), `size` (`$size.*`, required), `alt` |
| `button` | — | `label` (required), `action` (required), `variant` (`$button.*`, required), `payload` |
| `spacer` | — | `size` (`$space.*`) or `grow` (one required) |

## Layout semantics

- `stack` lays children out vertically; `row` horizontally. `spacing` is the gap
  between children; `padding` is inner padding on all sides.
- `align` positions children on the cross axis. Default `start`.
- `grow` (integer ≥ 0, default 0) distributes main-axis space by pure weight:
  CSS `flex-grow: N; flex-basis: 0%` — two `grow: 1` siblings split 50/50
  regardless of content width. Exception: a `spacer` with both `size` and
  `grow` keeps its size as the basis. Fixed dimensions exist only via
  `$size.*` tokens on `image`/`spacer`.
- The **root node fills the viewport main axis** (web: `min-height: 100vh`),
  so a `grow` spacer can push content to the screen's bottom edge.
- `card` lays children out like a `stack` with `align: stretch` and no gap;
  use an inner `stack` for spacing between card contents.
- `image` renders as a `size`×`size` square box (cross-axis too), never
  shrinking; `text` always renders in `$color.ink` (v1 has no text-color
  prop); `button` labels render at 15px weight 600.

## Tokens

Every visual value is a token reference: `$group.name` (pattern
`^\$[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$`). Raw hex colors, pixel numbers, or font
values in a screen document are invalid — schema + `check_conventions.py` both
reject them. Groups in v1: `space`, `size`, `color`, `type`, `radius`, `card`,
`button`. `tokens/tokens.json` is the single source of raw values.

## Bindings & interpolation

- `bind`: dot-path into the binding payload (`"bind": "order.total_cents"`);
  numeric segments index into arrays (`"bind": "products.0.name"`).
- `value`/`src`/`payload` values support `{path}` interpolation.
- `format`: optional; v1 formatters: `money` (integer cents → `$12.34`),
  `count` (integer → localized string).
- **Fail-soft rule:** an unresolvable path renders as empty AND logs a console
  warning (`mosaic: unresolved binding <path> in <screen>`). Never throws.

## Actions

Buttons declare `action` (snake_case name) + optional `payload` (interpolated).
Clicking POSTs `{"screen", "action", "payload"}` to `/actions`; the server logs
it and returns `{"status": "ok"}`. No client-side handling in v1.

## Renderer contract (any platform)

1. Fetch `/tokens` once; resolve `$refs` at render time; a missing token is a
   **hard error** (framework bug — fail loud).
2. Unknown node `type` renders a visible error box (`mosaic: unknown component
   <type>`) — never silently skipped.
3. Layout must implement the semantics above exactly; visual fidelity of a
   screen is defined as: layout math per spec + token values per tokens.json.
4. Unresolved bindings: fail-soft (empty + warning), per above.
5. Renderers expose node identity to tooling: each rendered node carries its
   index path and DSL type (web: `data-m-path`/`data-m-type`, wrapper:
   `data-m-screen` + `data-m-ready` once fully rendered). See
   RENDERER_GUIDE.md — the verification harness greps the tree by these.

## Server contract

- `GET /screens/{name}` → the document, with `ETag: W/"<name>-v<version>"`;
  honors `If-None-Match` with `304`.
- `PUT /screens/{name}` → publish an updated document (schema-validated;
  name must match the route; `version` must increase, else `409`). Served
  immediately, in memory; a restart re-syncs from disk. **Publishing must be
  visible to every client — including clients revalidating with a cached
  ETag: after a publish, a stale `If-None-Match` gets `200` + the new
  document, never `304`.** Caching stays mandatory: an up-to-date validator
  still gets `304`.
- `GET /screens` → list of `{name, version}`.
- `GET /tokens` → tokens.json.
- `GET /api/...` → seeded app data (products, orders).
- `POST /actions` → log + ack.
- `POST /screens/{name}/validate` → validate a candidate document against the
  schema; returns `{valid: bool, errors: [...]}` (authoring helper).
- All screen documents are schema-validated at server startup; an invalid
  screen fails the boot.
