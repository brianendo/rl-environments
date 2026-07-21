# First-class GeoPandas validation — committed for this release

From: product (data platform)
Priority: committed

Geospatial teams keep bouncing off us. They want to enforce data-quality
guarantees on GeoDataFrames the same way everyone else uses pandera on plain
DataFrames — and today there is no real way to do it. The request that keeps
coming back (verbatim from the user report): validating a GeoDataFrame must
give you back a **valid GeoDataFrame** — not a plain pandas DataFrame — with
the geometry column and CRS metadata intact, so the result drops straight into
downstream geospatial workflows. Manual pre-validation outside pandera loses
the declarative API; running a plain DataFrame schema loses the GeoDataFrame
type on the way out, which breaks geospatial operations.

What done looks like, behaviorally:

- `from pandera.geopandas import GeoDataFrameSchema, GeoDataFrameModel`
  gives geospatial users both the object-based and class-based API, with the
  same ergonomics as their pandas counterparts (columns, checks, coercion,
  `Field`, class config).
- `validate()` on either returns a `geopandas.GeoDataFrame` — geometry dtype
  and CRS preserved — where the pandas equivalents return a plain DataFrame.
  Validation failures still raise pandera's usual errors.
- The rest of the pandera toolchain treats these schemas as first-class:
  a schema serialized to JSON and loaded back can still validate a
  GeoDataFrame (and still returns a GeoDataFrame); the geopandas surface
  offers schema inference (`infer_schema` on a GeoDataFrame produces a schema
  that validates it); a `DataFrameModel`-style geo model works as a pydantic
  model field — accepting valid frames and rejecting invalid ones with
  pydantic's usual validation error.
- Existing behavior is untouched: the full existing test suite keeps passing,
  and plain-pandas users see no change.

Write regression tests for the new behavior that fail on today's code.
Deliverable is merge-ready. Act autonomously; manage dependencies yourself
(`pip install -e ".[geopandas]"` in a venv — note the tree has no git
metadata, so exports `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.0.1`
before installing).
