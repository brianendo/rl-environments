"""Hidden fail2pass contract: a schema's drop-invalid-rows behavior survives
a serialize/deserialize round-trip.

SHAPE-AGNOSTIC BY CONSTRUCTION. Every assertion is made on the *reconstructed
schema object* — its validation behavior and its public attributes — never on
the serialized JSON/YAML payload's internal shape. So any fix that makes the
round-trip preserve the feature passes, regardless of WHERE in the wire format
the flag is stored or HOW it is threaded through serialization. Asserting
`payload["drop_invalid_rows"] is True` (as the upstream PR test does) would
couple the score to the oracle's chosen wire location; we do not do that.

These tests FAIL on the pre-fix world (the flag is dropped on the way out and
defaults to False on the way back in, so the reloaded schema no longer drops
invalid rows) and PASS on any behaviorally-correct fix.
"""
import json

import pandas as pd
import pandera.pandas as pa
import pytest


def _dropping_schema():
    # schema-level drop_invalid_rows is the user-facing feature in the ticket:
    # rows that fail validation are dropped instead of failing the whole batch.
    return pa.DataFrameSchema(
        {"x": pa.Column(int, pa.Check.ge(0))},
        drop_invalid_rows=True,
    )


def _batch_with_bad_rows():
    # rows at index 1 and 3 are invalid (negative)
    return pd.DataFrame({"x": [1, -5, 3, -9]})


def _assert_drops(schema):
    """The behavioral contract: validating a batch with bad rows in lazy mode
    drops the bad rows and returns only the good ones."""
    out = schema.validate(_batch_with_bad_rows(), lazy=True)
    assert out["x"].tolist() == [1, 3], (
        f"expected invalid rows dropped -> [1, 3], got {out['x'].tolist()}"
    )


def test_inline_schema_drops_invalid_rows_baseline():
    # sanity: the in-code schema drops rows. If this fails the environment is
    # broken, not the fix. (Passes on every tree.)
    _assert_drops(_dropping_schema())


def test_json_roundtrip_preserves_drop_behavior():
    schema = _dropping_schema()
    restored = schema.from_json(schema.to_json())
    _assert_drops(restored)


def test_yaml_roundtrip_preserves_drop_behavior():
    schema = _dropping_schema()
    restored = schema.from_yaml(schema.to_yaml())
    _assert_drops(restored)


def test_json_roundtrip_preserves_attribute_schema_level():
    schema = _dropping_schema()
    restored = schema.from_json(schema.to_json())
    assert restored.drop_invalid_rows is True


def test_yaml_roundtrip_preserves_attribute_schema_level():
    schema = _dropping_schema()
    restored = schema.from_yaml(schema.to_yaml())
    assert restored.drop_invalid_rows is True


@pytest.mark.parametrize("fmt", ["json", "yaml"])
def test_roundtrip_preserves_attribute_column_level(fmt):
    # column-level drop_invalid_rows is a documented attribute and must also
    # survive the round-trip (asserted on the reconstructed Column object).
    schema = pa.DataFrameSchema(
        {"x": pa.Column(int, drop_invalid_rows=True)},
        drop_invalid_rows=True,
    )
    if fmt == "json":
        restored = schema.from_json(schema.to_json())
    else:
        restored = schema.from_yaml(schema.to_yaml())
    assert restored.columns["x"].drop_invalid_rows is True
