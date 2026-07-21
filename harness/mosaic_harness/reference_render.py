#!/usr/bin/env python3
"""mosaic reference renderer: screen document + tokens + data payload → HTML.

Stdlib-only and dependency-free on purpose: the grading harness imports it as
the trusted renderer, and the identical file ships into task worlds as
`scripts/export_html.py` (a headless preview tool), so agents render with
exactly the code that grades them.

Layout mapping (the renderer-owned math, per docs/SPEC.md):
  - stack/row → flex column/row; `spacing` → gap; `padding` → padding;
    `align` → align-items (default **start**); child `grow` → flex-grow with
    flex-basis 0 (pure weight distribution; a sized spacer keeps its basis).
  - The root node fills the viewport main axis (min-height: 100vh) so
    grow-spacers can push content to the bottom.
  - card → flex column, align-items stretch, gap 0; variant supplies
    bg/radius/optional 1px border; `padding` prop as on stack.
  - text → span with $type.* size/weight/line_height; color is always
    $color.ink (the v1 DSL has no text-color prop).
  - image → size×size placeholder box ($color.line background); real image
    loading is a client concern, geometry is what's graded.
  - button → variant bg/fg/radius/pad_x/pad_y/optional border; label set in
    15px/600.
  - spacer → flex-basis size (main axis) or flex-grow; never shrinks.
  - body → background $color.bg, color $color.ink, system-ui font, margin 0.

Contract behaviors: missing token → KeyError (fail loud). Unknown component
type → visible error box with data-m-error. Unresolved binding → empty text +
a console.warn emitted into the page (fail soft).

CLI (world usage; run from the repo root):
    python scripts/export_html.py <screen_name> [--param order_id=ORD-1001]
        [--out preview.html]
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
from pathlib import Path

TOKEN_REF = re.compile(r"^\$([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+)$")
INTERP = re.compile(r"\{([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*)\}")


def _token(tokens: dict, ref: str):
    match = TOKEN_REF.match(ref)
    if not match:
        raise KeyError(f"not a token reference: {ref!r}")
    value = tokens
    for part in match.group(1).split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(f"missing token: {match.group(1)}")
        value = value[part]
    return value


def _bind_path(payload: dict, path: str):
    value = payload
    for part in path.split("."):
        if isinstance(value, list):
            if not part.isdigit() or int(part) >= len(value):
                return None
            value = value[int(part)]
        elif isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return None
    return value


def _format(value, fmt):
    if value is None:
        return None
    if fmt == "money":
        cents = int(value)
        sign = "-" if cents < 0 else ""
        return f"{sign}${abs(cents) / 100:,.2f}"
    if fmt == "count":
        return f"{int(value):,}"
    return str(value)


class _Renderer:
    def __init__(self, screen: dict, tokens: dict, payload: dict):
        self.screen_name = screen.get("screen", "?")
        self.tokens = tokens
        self.payload = payload
        self.warnings: list[str] = []

    def _warn_unresolved(self, path: str) -> None:
        self.warnings.append(f"mosaic: unresolved binding {path} in {self.screen_name}")

    def _interpolate(self, template: str) -> str:
        def repl(match: re.Match) -> str:
            value = _bind_path(self.payload, match.group(1))
            if value is None:
                self._warn_unresolved(match.group(1))
                return ""
            return str(value)

        return INTERP.sub(repl, template)

    def _text_content(self, node: dict) -> str:
        if "bind" in node:
            value = _bind_path(self.payload, node["bind"])
            if value is None:
                self._warn_unresolved(node["bind"])
                return ""
            return _format(value, node.get("format"))
        return self._interpolate(node.get("value", ""))

    def _grow(self, node: dict, zero_basis: bool = True) -> str:
        # grow is pure weight distribution (flex-basis 0), not remaining-space
        # sharing — that's what makes "two grow:1 cards split 50/50" hold
        # regardless of content width. A sized spacer keeps its basis.
        grow = node.get("grow", 0)
        if not grow:
            return ""
        return f"flex-grow:{grow};" + ("flex-basis:0%;" if zero_basis else "")

    def _container_css(self, node: dict, direction: str) -> str:
        css = f"display:flex;flex-direction:{direction};"
        css += f"gap:{_token(self.tokens, node['spacing'])}px;" if "spacing" in node else ""
        css += f"padding:{_token(self.tokens, node['padding'])}px;" if "padding" in node else ""
        align = {"start": "flex-start", "center": "center", "end": "flex-end",
                 "stretch": "stretch"}[node.get("align", "start")]
        css += f"align-items:{align};"
        css += self._grow(node)
        return css

    def render_node(self, node: dict, path: str, is_root: bool = False) -> str:
        node_type = node.get("type")
        attrs = f'data-m-path="{path}" data-m-type="{node_type}"'
        handler = getattr(self, f"_render_{node_type}", None)
        if handler is None:
            return (
                f'<div data-m-path="{path}" data-m-error="unknown-component" '
                f'style="border:2px solid #C00;color:#C00;padding:8px;">'
                f"mosaic: unknown component {html_lib.escape(str(node_type))}</div>"
            )
        return handler(node, path, attrs, is_root)

    def _children(self, node: dict, path: str) -> str:
        return "".join(
            self.render_node(child, f"{path}.{i}") for i, child in enumerate(node["children"])
        )

    def _render_stack(self, node, path, attrs, is_root):
        css = self._container_css(node, "column")
        if is_root:
            css += "min-height:100vh;"
        return f'<div {attrs} style="{css}">{self._children(node, path)}</div>'

    def _render_row(self, node, path, attrs, is_root):
        css = self._container_css(node, "row")
        if is_root:
            css += "min-height:100vh;"
        return f'<div {attrs} style="{css}">{self._children(node, path)}</div>'

    def _render_card(self, node, path, attrs, is_root):
        variant = _token(self.tokens, node["variant"])
        css = (
            "display:flex;flex-direction:column;align-items:stretch;"
            f"background-color:{variant['bg']};border-radius:{variant['radius']}px;"
        )
        if "border" in variant:
            css += f"border:1px solid {variant['border']};"
        if "padding" in node:
            css += f"padding:{_token(self.tokens, node['padding'])}px;"
        css += self._grow(node)
        return f'<div {attrs} style="{css}">{self._children(node, path)}</div>'

    def _render_text(self, node, path, attrs, is_root):
        style = _token(self.tokens, node["style"])
        css = (
            f"font-size:{style['size']}px;font-weight:{style['weight']};"
            f"line-height:{style['line_height']};"
        )
        css += self._grow(node)
        content = html_lib.escape(self._text_content(node) or "")
        return f'<span {attrs} style="{css}">{content}</span>'

    def _render_image(self, node, path, attrs, is_root):
        size = _token(self.tokens, node["size"])
        line = self.tokens["color"]["line"]
        alt = html_lib.escape(node.get("alt", ""))
        css = (
            f"width:{size}px;height:{size}px;flex-shrink:0;"
            f"background-color:{line};overflow:hidden;"
        )
        return f'<div {attrs} role="img" aria-label="{alt}" style="{css}"></div>'

    def _render_button(self, node, path, attrs, is_root):
        variant = _token(self.tokens, node["variant"])
        css = (
            f"background-color:{variant['bg']};color:{variant['fg']};"
            f"border-radius:{variant['radius']}px;"
            f"padding:{variant['pad_y']}px {variant['pad_x']}px;"
            "font-size:15px;font-weight:600;font-family:inherit;"
        )
        css += f"border:1px solid {variant['border']};" if "border" in variant else "border:none;"
        label = html_lib.escape(self._interpolate(node["label"]))
        return f'<button {attrs} style="{css}">{label}</button>'

    def _render_spacer(self, node, path, attrs, is_root):
        css = "flex-shrink:0;"
        has_size = "size" in node
        if has_size:
            css += f"flex-basis:{_token(self.tokens, node['size'])}px;"
        css += self._grow(node, zero_basis=not has_size)
        return f'<div {attrs} style="{css}"></div>'


def render_html(screen: dict, tokens: dict, payload: dict = None) -> str:
    """Render a screen document to a complete instrumented HTML page."""
    renderer = _Renderer(screen, tokens, payload or {})
    body = renderer.render_node(screen["root"], "0", is_root=True)
    warnings_js = "".join(
        f"<script>console.warn({json.dumps(w)})</script>" for w in renderer.warnings
    )
    bg = tokens["color"]["bg"]
    ink = tokens["color"]["ink"]
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        f"<title>{html_lib.escape(screen.get('screen', 'screen'))}</title>"
        "<style>*{margin:0;box-sizing:border-box}"
        f"body{{background:{bg};color:{ink};font-family:system-ui,sans-serif}}"
        "</style></head><body>"
        f'<div id="app" data-m-screen="{html_lib.escape(screen.get("screen", "?"))}" '
        f'data-m-ready="true">{body}</div>'
        f"{warnings_js}</body></html>"
    )


def resolve_source(source: str, params: dict, data: dict) -> dict:
    """Resolve a screen's data.source against seeded data — mirrors server/app.py."""
    path = source
    for key, value in params.items():
        path = path.replace("{" + key + "}", value)
    if path == "/api/storefront":
        return {"storefront": data["storefront"]}
    if path == "/api/products":
        return {"products": data["products"]}
    match = re.match(r"^/api/products/([^/]+)$", path)
    if match:
        for product in data["products"]:
            if product["id"] == match.group(1):
                return {"product": product}
        raise KeyError(f"product not found: {match.group(1)}")
    match = re.match(r"^/api/orders/([^/]+)$", path)
    if match:
        for order in data["orders"]:
            if order["id"] == match.group(1):
                return {"order": order}
        raise KeyError(f"order not found: {match.group(1)}")
    raise KeyError(f"unroutable data source: {source}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Render a mosaic screen to HTML.")
    parser.add_argument("screen", help="screen name (examples/screens/<name>.json)")
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE",
                        help="route param for the screen's data source")
    parser.add_argument("--out", type=Path, help="write HTML here (default: stdout)")
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="repo root (tokens/, data/, examples/)")
    args = parser.parse_args(argv)

    root = args.root
    screen = json.loads((root / "examples" / "screens" / f"{args.screen}.json").read_text())
    tokens = json.loads((root / "tokens" / "tokens.json").read_text())
    payload = {}
    if "data" in screen:
        data = json.loads((root / "data" / "data.json").read_text())
        params = dict(p.split("=", 1) for p in args.param)
        payload = resolve_source(screen["data"]["source"], params, data)

    html_text = render_html(screen, tokens, payload)
    if args.out:
        args.out.write_text(html_text)
        print(f"wrote {args.out}")
    else:
        print(html_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
