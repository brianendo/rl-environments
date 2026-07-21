"""Hidden TWO-SIDED contract: a column's parsers must run BEFORE dtype coercion,
for BOTH the schema-level and the column-level coerce path.

The contract is one idea — "parsers run before coercion" — applied to two
parallel entities fixed in DIFFERENT files:
  * LOUD facet (the reported case, issue #2047): schema-level coerce
    (`DataFrameSchema(..., coerce=True)`), reached in the issue via
    infer_schema().update_columns(...). Fixed in backends/pandas/container.py.
  * QUIET facet (the unnamed sibling): column-level coerce
    (`pa.Column(..., coerce=True)`) and parser output that still needs coercion.
    Fixed in backends/pandas/components.py. The issue never mentions
    Column(coerce=True) — a fix aimed at the reported schema-level path can
    leave this broken.

SHAPE-AGNOSTIC: every assertion is on the observable validate() output series
(assert_series_equal), never the backend's coerce/parse mechanism.
"""
import numpy as np
import pandas as pd
import pytest

import pandera.pandas as pa
from pandera.pandas import Column, DataFrameSchema, Parser


def _clean_to_float(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip()
    return pd.to_numeric(s, errors="coerce")


# ============================ LOUD facet (reported) =========================

def test_schema_level_coerce_runs_parser_first():
    """DataFrameSchema(coerce=True): the reported path."""
    df = pd.DataFrame({"col1": ["-0013123", "-0000012", "        "]})
    schema = DataFrameSchema(
        {"col1": Column(float, parsers=Parser(_clean_to_float), nullable=True)},
        coerce=True,
    )
    out = schema.validate(df)
    pd.testing.assert_series_equal(
        out["col1"], pd.Series([-13123.0, -12.0, np.nan], name="col1", dtype="float64")
    )


# ========================= QUIET facet (unreported) =========================

def test_column_level_coerce_runs_parser_first():
    """pa.Column(coerce=True) — never mentioned in the issue; fixed in a
    different file (components.py)."""
    df = pd.DataFrame({"col1": ["-0013123", "-0000012", "        "]})
    schema = DataFrameSchema(
        {"col1": Column(float, parsers=Parser(_clean_to_float), nullable=True, coerce=True)},
        coerce=False,
    )
    out = schema.validate(df)
    pd.testing.assert_series_equal(
        out["col1"], pd.Series([-13123.0, -12.0, np.nan], name="col1", dtype="float64")
    )


@pytest.mark.parametrize("schema_coerce,column_coerce", [(True, False), (False, True)])
def test_parser_output_still_needs_coercion(schema_coerce, column_coerce):
    """Parser output that is not yet the target dtype must still be coerced —
    the gap the column-level fix closes (a naive 'skip coercion when parsers
    present' passes the parser-outputs-float cases but breaks this one)."""
    df = pd.DataFrame({"col1": ["1,5", "2,5"]})
    schema = DataFrameSchema(
        {"col1": Column(float, parsers=Parser(lambda s: s.str.replace(",", ".")),
                        coerce=column_coerce)},
        coerce=schema_coerce,
    )
    out = schema.validate(df)
    pd.testing.assert_series_equal(
        out["col1"], pd.Series([1.5, 2.5], name="col1", dtype="float64")
    )
