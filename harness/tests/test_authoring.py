"""Task-asset generation: ground-truth screen → expected-spec (+ mock).

Round-trip property: a generated spec passes 100% against its own render and
catches a perturbed render.
"""
import json

from mosaic_harness.authoring import build_expected, build_text_expected
from mosaic_harness.reference_render import render_html
from mosaic_harness.render import render_and_extract
from mosaic_harness.verify import verify

from tests.test_reference_render import TOKENS

DOC = {
    "screen": "demo",
    "version": 1,
    "root": {
        "type": "stack", "padding": "$space.lg", "spacing": "$space.md", "align": "stretch",
        "children": [
            {"type": "text", "value": "Order {order.id}", "style": "$type.title"},
            {"type": "row", "spacing": "$space.sm", "children": [
                {"type": "text", "value": "Total", "style": "$type.body", "grow": 1},
                {"type": "text", "bind": "order.total_cents", "style": "$type.body", "format": "money"},
            ]},
            {"type": "spacer", "grow": 1},
            {"type": "button", "label": "Track", "action": "track", "variant": "$button.primary"},
        ],
    },
}
PAYLOAD_A = {"order": {"id": "ORD-1", "total_cents": 1000}}
PAYLOAD_B = {"order": {"id": "ORD-2", "total_cents": 777}}


def _render_to_file(tmp_path, doc, payload, name):
    path = tmp_path / f"{name}.html"
    path.write_text(render_html(doc, TOKENS, payload=payload))
    return path.as_uri()


def test_generated_spec_roundtrips_against_own_render(tmp_path):
    url = _render_to_file(tmp_path, DOC, PAYLOAD_A, "truth")
    extraction = render_and_extract(url, viewport=(390, 700))
    expected = build_expected(extraction)
    report = verify(url, expected=expected)
    assert report["checks_passed"] == report["checks_total"] > 0
    # every node appears as a present check — path-free by design
    assert all(c["kind"] == "present" for c in expected["checks"])


def test_generated_spec_catches_perturbed_render(tmp_path):
    truth_url = _render_to_file(tmp_path, DOC, PAYLOAD_A, "truth")
    extraction = render_and_extract(truth_url, viewport=(390, 700))
    expected = build_expected(extraction)

    wrong = json.loads(json.dumps(DOC))
    wrong["root"]["spacing"] = "$space.sm"  # 8 instead of 16
    wrong["root"]["children"][0]["style"] = "$type.body"  # title downgraded
    wrong_url = _render_to_file(tmp_path, wrong, PAYLOAD_A, "wrong")
    report = verify(wrong_url, expected=expected)
    assert report["checks_passed"] < report["checks_total"]


def test_text_expected_distinguishes_bound_from_hardcoded(tmp_path):
    truth_a_url = _render_to_file(tmp_path, DOC, PAYLOAD_A, "truth_a")
    extraction_a = render_and_extract(truth_a_url, viewport=(390, 700))
    # ground truth rendered under payload B (the hidden grading payload)
    truth_b_url = _render_to_file(tmp_path, DOC, PAYLOAD_B, "truth_b")
    extraction_b = render_and_extract(truth_b_url, viewport=(390, 700))
    text_expected = build_text_expected(extraction_b, baseline=extraction_a)
    assert all("text" in c for c in text_expected["checks"])
    # only payload-sensitive texts survive: the title ("Order ORD-2") and the
    # money value — static labels ("Total") and button labels are excluded
    texts = sorted(c["text"] for c in text_expected["checks"])
    assert texts == ["$7.77", "Order ORD-2"]
    # binding checks are position-free: layout mistakes are graded elsewhere,
    # a correctly bound but mis-laid-out screen still passes here
    assert all("rect" not in c for c in text_expected["checks"])

    # correctly bound but badly laid out still passes the binding spec
    shifted = json.loads(json.dumps(DOC))
    shifted["root"]["spacing"] = "$space.xl"
    shifted_url = _render_to_file(tmp_path, shifted, PAYLOAD_B, "shifted")
    report = verify(shifted_url, expected=text_expected)
    assert report["checks_passed"] == report["checks_total"]

    # a bound solution rendered under B passes
    report = verify(truth_b_url, expected=text_expected)
    assert report["checks_passed"] == report["checks_total"]

    # a hardcoded solution (payload-A strings baked in) rendered under B fails
    hardcoded = json.loads(json.dumps(DOC))
    hardcoded["root"]["children"][0] = {"type": "text", "value": "Order ORD-1", "style": "$type.title"}
    hardcoded["root"]["children"][1]["children"][1] = {
        "type": "text", "value": "$10.00", "style": "$type.body"
    }
    hardcoded_url = _render_to_file(tmp_path, hardcoded, PAYLOAD_B, "hardcoded")
    report = verify(hardcoded_url, expected=text_expected)
    assert report["checks_passed"] < report["checks_total"]


def test_generate_supports_alternate_grade_data(tmp_path):
    """Screens without route params (e.g. /api/products) still get a binding
    trap: payload B comes from an alternate data file, not a different param."""
    from mosaic_harness.authoring import generate

    world = tmp_path / "world"
    (world / "tokens").mkdir(parents=True)
    (world / "data").mkdir()
    (world / "tokens" / "tokens.json").write_text(json.dumps(TOKENS))
    (world / "data" / "data.json").write_text(json.dumps(
        {"storefront": {"tagline": "hand-made goods"}}
    ))
    alt = tmp_path / "grade_data.json"
    alt.write_text(json.dumps({"storefront": {"tagline": "everything must go"}}))

    doc = {
        "screen": "banner", "version": 1,
        "data": {"source": "/api/storefront"},
        "root": {"type": "stack", "children": [
            {"type": "text", "bind": "storefront.tagline", "style": "$type.body"},
            {"type": "text", "value": "Shop", "style": "$type.title"},
        ]},
    }
    out = tmp_path / "out"
    result = generate(
        screen=doc, world=world, params={}, grade_params={},
        viewport=(390, 400), out_dir=out, grade_data=alt,
    )
    texts = [c["text"] for c in result["text_expected"]["checks"]]
    assert texts == ["everything must go"]  # only the payload-sensitive text
    assert (out / "mock.png").exists()
