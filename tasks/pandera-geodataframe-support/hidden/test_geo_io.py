"""Unit 3 — serialization: JSON round-trip keeps geo validation working."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandera as pa

from _fixtures import assert_geo_result, small_gdf


def test_json_roundtrip_still_validates_geodataframe():
    from pandera.geopandas import GeoDataFrameSchema

    schema = GeoDataFrameSchema(
        {
            "region": pa.Column(str),
            "population": pa.Column(int),
        }
    )
    payload = schema.to_json()
    assert isinstance(payload, str) and payload.strip()

    loaded = GeoDataFrameSchema.from_json(payload)
    gdf = small_gdf()
    assert_geo_result(loaded.validate(gdf), gdf)
