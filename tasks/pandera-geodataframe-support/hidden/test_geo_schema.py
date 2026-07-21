"""Unit 1 — object-based API: GeoDataFrameSchema."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandera as pa
import pytest

from _fixtures import assert_geo_result, small_gdf


def test_schema_validate_returns_geodataframe():
    from pandera.geopandas import GeoDataFrameSchema

    schema = GeoDataFrameSchema(
        {
            "region": pa.Column(str),
            "population": pa.Column(int, pa.Check.ge(0)),
        }
    )
    gdf = small_gdf()
    assert_geo_result(schema.validate(gdf), gdf)


def test_schema_failures_still_raise():
    from pandera.geopandas import GeoDataFrameSchema

    schema = GeoDataFrameSchema({"population": pa.Column(int, pa.Check.ge(10_000))})
    with pytest.raises(pa.errors.SchemaError):
        schema.validate(small_gdf())


def test_schema_coercion_preserves_geo():
    from pandera.geopandas import GeoDataFrameSchema

    schema = GeoDataFrameSchema({"population": pa.Column(float, coerce=True)})
    gdf = small_gdf()
    out = schema.validate(gdf)
    assert_geo_result(out, gdf)
    assert str(out["population"].dtype).startswith("float")
