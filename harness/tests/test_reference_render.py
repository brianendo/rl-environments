"""Reference renderer: DSL + tokens + data payload → instrumented HTML.

The trusted grading renderer (stdlib-only). String-level tests pin the
contract; Playwright tests pin the layout math.
"""
import json
from pathlib import Path

import pytest

from mosaic_harness.reference_render import render_html, resolve_source
from mosaic_harness.render import render_and_extract

TOKENS = {
    "space": {"xs": 4, "sm": 8, "md": 16, "lg": 24, "xl": 40},
    "size": {"icon": 24, "thumb": 64, "hero": 240, "avatar": 40},
    "color": {
        "bg": "#F7F5F0", "surface": "#FFFFFF", "ink": "#22221E",
        "ink_muted": "#6E6A5E", "accent": "#2F6F4F", "on_accent": "#FFFFFF",
        "danger": "#A33B2B", "on_danger": "#FFFFFF", "line": "#E4E0D6",
    },
    "type": {
        "title": {"size": 24, "weight": 700, "line_height": 1.2},
        "body": {"size": 15, "weight": 400, "line_height": 1.5},
        "caption": {"size": 12, "weight": 400, "line_height": 1.4},
    },
    "radius": {"sm": 4, "md": 8, "lg": 16},
    "card": {
        "default": {"bg": "#FFFFFF", "radius": 8, "border": "#E4E0D6"},
        "tinted": {"bg": "#EDF3EE", "radius": 8, "border": "#E4E0D6"},
    },
    "button": {
        "primary": {"bg": "#2F6F4F", "fg": "#FFFFFF", "radius": 8, "pad_x": 16, "pad_y": 10},
        "secondary": {"bg": "#FFFFFF", "fg": "#22221E", "radius": 8, "pad_x": 16, "pad_y": 10,
                      "border": "#E4E0D6"},
    },
}


def _screen(root: dict, **extra) -> dict:
    return {"screen": "t", "version": 1, "root": root, **extra}


def _render_file(tmp_path: Path, doc: dict, payload=None, viewport=(390, 700)):
    html_text = render_html(doc, TOKENS, payload=payload)
    path = tmp_path / "screen.html"
    path.write_text(html_text)
    return render_and_extract(path.as_uri(), viewport=viewport)


# ---------- string-level: instrumentation + bindings + contract ----------

def test_emits_instrumentation_attributes():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "value": "Hi", "style": "$type.body"},
    ]})
    html_text = render_html(doc, TOKENS)
    assert 'data-m-screen="t"' in html_text
    assert 'data-m-ready="true"' in html_text
    assert 'data-m-path="0"' in html_text and 'data-m-type="stack"' in html_text
    assert 'data-m-path="0.0"' in html_text and 'data-m-type="text"' in html_text


def test_missing_token_is_a_hard_error():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "value": "Hi", "style": "$type.nope"},
    ]})
    with pytest.raises(KeyError, match="type.nope"):
        render_html(doc, TOKENS)


def test_unknown_component_renders_visible_error_box():
    doc = _screen({"type": "stack", "children": [{"type": "badge", "value": "x"}]})
    html_text = render_html(doc, TOKENS)
    assert "data-m-error" in html_text
    assert "unknown component" in html_text


def test_binding_with_money_and_count_formats():
    doc = _screen(
        {"type": "stack", "children": [
            {"type": "text", "bind": "order.total_cents", "style": "$type.body", "format": "money"},
            {"type": "text", "bind": "order.item_count", "style": "$type.body", "format": "count"},
        ]},
        data={"source": "/api/orders/{order_id}"},
    )
    html_text = render_html(doc, TOKENS, payload={"order": {"total_cents": 123456, "item_count": 1200}})
    assert "$1,234.56" in html_text
    assert "1,200" in html_text


def test_value_interpolation():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "value": "Order {order.id}", "style": "$type.body"},
    ]})
    html_text = render_html(doc, TOKENS, payload={"order": {"id": "ORD-9"}})
    assert "Order ORD-9" in html_text


def test_unresolved_binding_fails_soft_with_console_warning():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "bind": "order.nope", "style": "$type.body"},
    ]})
    html_text = render_html(doc, TOKENS, payload={"order": {}})
    assert "console.warn" in html_text
    assert "unresolved binding" in html_text


def test_text_content_is_html_escaped():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "value": "<b>&", "style": "$type.body"},
    ]})
    html_text = render_html(doc, TOKENS)
    assert "<b>&" not in html_text
    assert "&lt;b&gt;&amp;" in html_text


# ---------- resolve_source: server-route mirror ----------

DATA = {
    "storefront": {"tagline": "hi"},
    "products": [{"id": "P1", "name": "Mug"}],
    "orders": [{"id": "ORD-1", "total_cents": 500}],
}


def test_resolve_source_routes():
    assert resolve_source("/api/storefront", {}, DATA) == {"storefront": {"tagline": "hi"}}
    assert resolve_source("/api/products", {}, DATA) == {"products": DATA["products"]}
    assert resolve_source("/api/products/{product_id}", {"product_id": "P1"}, DATA) == {
        "product": {"id": "P1", "name": "Mug"}
    }
    assert resolve_source("/api/orders/{order_id}", {"order_id": "ORD-1"}, DATA) == {
        "order": {"id": "ORD-1", "total_cents": 500}
    }
    with pytest.raises(KeyError):
        resolve_source("/api/orders/{order_id}", {"order_id": "ORD-404"}, DATA)


# ---------- playwright-level: layout math per SPEC ----------

def test_stack_spacing_padding_and_default_align_start(tmp_path):
    doc = _screen({
        "type": "stack", "padding": "$space.lg", "spacing": "$space.sm",
        "children": [
            {"type": "text", "value": "A", "style": "$type.title"},
            {"type": "text", "value": "B", "style": "$type.body"},
        ],
    })
    result = _render_file(tmp_path, doc)
    by_path = {n["path"]: n for n in result["nodes"]}
    a, b = by_path["0.0"], by_path["0.1"]
    assert a["rect"]["x"] == pytest.approx(24, abs=0.5)
    assert b["rect"]["y"] - (a["rect"]["y"] + a["rect"]["height"]) == pytest.approx(8, abs=0.5)
    # default align = start: text keeps intrinsic width, far narrower than viewport
    assert a["rect"]["width"] < 100


def test_grow_splits_row_and_spacer_pushes_to_bottom(tmp_path):
    doc = _screen({
        "type": "stack", "padding": "$space.lg", "spacing": "$space.md", "align": "stretch",
        "children": [
            {"type": "row", "spacing": "$space.md", "align": "stretch", "children": [
                {"type": "card", "variant": "$card.default", "padding": "$space.md", "grow": 1,
                 "children": [{"type": "text", "value": "12", "style": "$type.title"}]},
                {"type": "card", "variant": "$card.tinted", "padding": "$space.md", "grow": 1,
                 "children": [{"type": "text", "value": "3", "style": "$type.title"}]},
            ]},
            {"type": "spacer", "grow": 1},
            {"type": "button", "label": "Go", "action": "go", "variant": "$button.primary"},
        ],
    })
    result = _render_file(tmp_path, doc, viewport=(390, 700))
    by_path = {n["path"]: n for n in result["nodes"]}
    card_a, card_b = by_path["0.0.0"], by_path["0.0.1"]
    # 50/50 split of (390 - 2*24 padding - 16 gap) = 326 → 163 each
    assert card_a["rect"]["width"] == pytest.approx(163, abs=1)
    assert card_b["rect"]["width"] == pytest.approx(163, abs=1)
    assert card_b["styles"]["backgroundColor"] == "rgb(237, 243, 238)"  # tinted
    # grow spacer pushes the button to the bottom: root fills the viewport
    button = by_path["0.2"]
    assert button["rect"]["y"] + button["rect"]["height"] == pytest.approx(700 - 24, abs=1)
    # align stretch: button is full content width
    assert button["rect"]["width"] == pytest.approx(390 - 48, abs=1)


def test_align_center_and_fixed_spacer_and_image_box(tmp_path):
    doc = _screen({
        "type": "stack", "align": "center", "spacing": "$space.sm",
        "children": [
            {"type": "image", "src": "/static/x.png", "size": "$size.thumb", "alt": "x"},
            {"type": "spacer", "size": "$space.xl"},
            {"type": "text", "value": "Centered", "style": "$type.caption"},
        ],
    })
    result = _render_file(tmp_path, doc, viewport=(390, 700))
    by_path = {n["path"]: n for n in result["nodes"]}
    image = by_path["0.0"]
    assert image["rect"]["width"] == pytest.approx(64, abs=0.5)
    assert image["rect"]["height"] == pytest.approx(64, abs=0.5)
    # centered on the cross axis
    center = image["rect"]["x"] + image["rect"]["width"] / 2
    assert center == pytest.approx(195, abs=1)
    spacer = by_path["0.1"]
    assert spacer["rect"]["height"] == pytest.approx(40, abs=0.5)
    text = by_path["0.2"]
    text_center = text["rect"]["x"] + text["rect"]["width"] / 2
    assert text_center == pytest.approx(195, abs=1)


def test_button_variant_styling(tmp_path):
    doc = _screen({
        "type": "stack", "children": [
            {"type": "button", "label": "Buy", "action": "buy", "variant": "$button.primary"},
            {"type": "button", "label": "Later", "action": "later", "variant": "$button.secondary"},
        ],
    })
    result = _render_file(tmp_path, doc)
    by_path = {n["path"]: n for n in result["nodes"]}
    primary, secondary = by_path["0.0"], by_path["0.1"]
    assert primary["styles"]["backgroundColor"] == "rgb(47, 111, 79)"
    assert primary["styles"]["color"] == "rgb(255, 255, 255)"
    assert primary["styles"]["borderRadius"] == "8px"
    assert secondary["styles"]["backgroundColor"] == "rgb(255, 255, 255)"
    assert secondary["styles"]["borderColor"] == "rgb(228, 224, 214)"


def test_binding_traverses_list_indices():
    doc = _screen({"type": "stack", "children": [
        {"type": "text", "bind": "products.0.name", "style": "$type.body"},
        {"type": "text", "bind": "products.1.price_cents", "style": "$type.body", "format": "money"},
    ]})
    payload = {"products": [{"name": "Mug"}, {"price_cents": 1250}]}
    html_text = render_html(doc, TOKENS, payload=payload)
    assert "Mug" in html_text
    assert "$12.50" in html_text
    assert "console.warn" not in html_text
