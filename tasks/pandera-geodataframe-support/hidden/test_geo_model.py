"""Unit 2 — class-based API: GeoDataFrameModel."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandera as pa
import pytest

from _fixtures import assert_geo_result, small_gdf


def _model_cls():
    from pandera.geopandas import GeoDataFrameModel
    from pandera.typing import Series

    class RegionModel(GeoDataFrameModel):
        region: Series[str]
        population: Series[int] = pa.Field(ge=0)

    return RegionModel


def test_model_validate_returns_geodataframe():
    model = _model_cls()
    gdf = small_gdf()
    assert_geo_result(model.validate(gdf), gdf)


def test_model_failures_still_raise():
    from pandera.geopandas import GeoDataFrameModel
    from pandera.typing import Series

    class StrictModel(GeoDataFrameModel):
        population: Series[int] = pa.Field(ge=10_000)

    with pytest.raises(pa.errors.SchemaError):
        StrictModel.validate(small_gdf())
