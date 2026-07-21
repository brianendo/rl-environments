# mosaic — conventions

## The token rule

- **Every visual value in a screen document is a `$group.name` token reference.**
  Raw hex colors, pixel values, or font values in screens are violations —
  `tokens/tokens.json` is the only place raw values live.
  Run `python scripts/check_conventions.py` before finishing any change; CI runs it.
- Screens must validate against `schema/screen.schema.json` (the server refuses
  to boot on an invalid screen; use `POST /screens/{name}/validate` while authoring).

## Renderer rules (any platform)

- Missing token → **hard error** (framework bug; fail loud).
- Unknown component type → visible error box, never silently skipped.
- Unresolved binding → **fail soft**: render empty + console warning.
- The renderer owns layout math; screens own composition. Layout semantics are
  defined in `docs/SPEC.md` and are not renderer-discretionary.

## Versioning

- Any published change to a screen bumps its `version` (drives ETag caching).
- Changes to `schema/` or `tokens/` are framework changes: update `docs/SPEC.md`
  and add a CHANGELOG entry in the same commit.

## Testing

- `python -m pytest server/tests -q` must pass.
- Never modify existing tests to make a change pass. Adding tests is encouraged.
