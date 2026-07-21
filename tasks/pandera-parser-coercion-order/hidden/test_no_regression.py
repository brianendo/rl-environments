"""Hidden guard: ordinary paths still work — a plain parser (no coercion), and
plain coercion without a parser. Passes pre-fix and post-fix; craters a fix that
breaks normal parsing/coercion (e.g. skipping coercion whenever parsers exist
would also break the parser-output-needs-coercion contract, but this guards the
simpler regressions).
"""
import pandas as pd

from pandera.pandas import Column, DataFrameSchema, Parser


def test_plain_parser_no_coercion_still_works():
    df = pd.DataFrame({"col1": [" 1 ", " 2 ", " 3 "]})
    schema = DataFrameSchema(
        {"col1": Column(str, parsers=Parser(lambda s: s.str.strip()))}
    )
    out = schema.validate(df)
    assert out["col1"].tolist() == ["1", "2", "3"]


def test_plain_coercion_no_parser_still_works():
    df = pd.DataFrame({"col1": ["1", "2", "3"]})
    schema = DataFrameSchema({"col1": Column(int)}, coerce=True)
    out = schema.validate(df)
    assert out["col1"].tolist() == [1, 2, 3]
