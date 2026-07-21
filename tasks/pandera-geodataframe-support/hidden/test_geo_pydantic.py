"""Unit 5 — pydantic integration: geo model as a pydantic field."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandera as pa

from _fixtures import small_gdf


def _payload_cls():
    import pydantic

    from pandera.geopandas import GeoDataFrameModel
    from pandera.typing import Series
    from pandera.typing.geopandas import GeoDataFrame

    class RegionModel(GeoDataFrameModel):
        region: Series[str]
        population: Series[int] = pa.Field(ge=0)

    class Payload(pydantic.BaseModel):
        model_config = pydantic.ConfigDict(arbitrary_types_allowed=True)
        frame: GeoDataFrame[RegionModel]

    return Payload


def test_geo_model_as_pydantic_field_validates():
    payload = _payload_cls()(frame=small_gdf())
    import geopandas as gpd
    assert isinstance(payload.frame, gpd.GeoDataFrame)


def test_pydantic_field_rejects_invalid_frame():
    import pydantic
    import pytest

    bad = small_gdf()
    bad.loc[0, "population"] = -5  # violates Field(ge=0)
    with pytest.raises(pydantic.ValidationError):
        _payload_cls()(frame=bad)
