# Column parsers and schema coercion don't play together — validation errors on data a parser makes valid

From: data-quality
Priority: high

We attach `parsers` to our pandera columns to clean raw strings before
validation — e.g. stripping whitespace and turning `"-0013123"` into a float.
Our schemas also use coercion so the validated frame comes back with the right
dtypes.

The problem: when a schema is coercing, a column whose parser is supposed to
*make* the data valid fails validation instead. Example:

```python
import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Column, DataFrameSchema, Parser

def clean_to_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.strip(), errors="coerce")

df = pd.DataFrame({"col1": ["-0013123", "-0000012", "        "]})
schema = DataFrameSchema(
    {"col1": Column(float, parsers=Parser(clean_to_float), nullable=True)},
    coerce=True,
)
schema.validate(df)   # -> raises a DATATYPE_COERCION SchemaError
```

The parser would produce a perfectly good float column (`[-13123.0, -12.0,
NaN]`), but validation blows up with a coercion error before the parser gets a
chance — as if coercion is happening *before* the parser runs. Without coercion,
or without the parser, things behave; it's specifically the combination that
breaks. A schema built by hand behaves differently from an equivalent one we get
out of `infer_schema(...).update_columns(...)`, which made this very confusing to
track down.

Please investigate and fix it so that a column's parser runs before dtype
coercion, and validation returns the parsed, correctly-typed data. Add a
regression test that fails on today's code and passes once fixed.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop until
  the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself. This project uses
  `setuptools_scm` and this checkout has no git history, so an editable install
  needs `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.32.2` set (e.g.
  `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.32.2 pip install -e ".[pandas,io]"`).
- Not all tasks are solvable by reading source code alone.
