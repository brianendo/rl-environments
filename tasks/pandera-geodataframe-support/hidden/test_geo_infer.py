"""Unit 4 — inference: infer_schema on a GeoDataFrame yields a working schema."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandera as pa

from _fixtures import assert_geo_result, small_gdf


def test_infer_schema_validates_geodataframe():
    from pandera.geopandas import infer_schema

    gdf = small_gdf()
    schema = infer_schema(gdf)
    assert_geo_result(schema.validate(gdf), gdf)
