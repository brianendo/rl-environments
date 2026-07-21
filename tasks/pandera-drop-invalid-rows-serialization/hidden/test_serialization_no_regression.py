"""Hidden guard checkpoint: the fix must not break serialization in general,
and must not "fix" the bug by fabricating the flag.

This suite PASSES on the pre-fix world (it is not a fail2pass facet). It exists
to crater two rejected fix shapes (see task.toml):

  * "hardcode drop_invalid_rows=True on deserialize"  -> test_false_stays_false
    catches it: a schema that never dropped rows must not start dropping them
    after a round-trip.
  * any fix that damages general schema serialization -> the rich round-trip
    equality tests catch it.

All assertions are on reconstructed objects / observed behavior, never on the
wire format.
"""
import pandas as pd
import pandera.pandas as pa
import pytest


@pytest.mark.parametrize("fmt", ["json", "yaml"])
def test_false_stays_false(fmt):
    # A schema WITHOUT drop_invalid_rows must round-trip to a schema that still
    # raises on invalid rows (i.e. drop stays off) — not silently flipped on.
    schema = pa.DataFrameSchema({"x": pa.Column(int, pa.Check.ge(0))})  # default False
    if fmt == "json":
        restored = schema.from_json(schema.to_json())
    else:
        restored = schema.from_yaml(schema.to_yaml())
    assert restored.drop_invalid_rows is False
    bad = pd.DataFrame({"x": [1, -5, 3]})
    with pytest.raises(pa.errors.SchemaErrors):
        restored.validate(bad, lazy=True)


@pytest.mark.parametrize("fmt", ["json", "yaml"])
def test_rich_schema_roundtrip_equal(fmt):
    # A schema exercising many attributes must round-trip unchanged, so a fix
    # to the drop_invalid_rows path cannot collaterally damage serialization.
    rich = pa.DataFrameSchema(
        {
            "a": pa.Column(int, pa.Check.ge(0), nullable=False, coerce=True,
                           description="d", title="t"),
            "b": pa.Column(float, pa.Check.in_range(0.0, 1.0), nullable=True),
            "c": pa.Column(str, unique=True),
        },
        index=pa.Index(int, name="idx"),
        coerce=True,
        strict=True,
        name="rich",
        ordered=True,
    )
    if fmt == "json":
        restored = rich.from_json(rich.to_json())
    else:
        restored = rich.from_yaml(rich.to_yaml())
    assert restored == rich
