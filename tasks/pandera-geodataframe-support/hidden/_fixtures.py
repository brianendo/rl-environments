"""Shared geo fixtures for the hidden contract tests (verifier-owned).

Everything here is built from scratch — nothing is adapted from upstream's
test suite. Only the public surface pinned by the ticket is exercised.
"""
import geopandas as gpd
from shapely.geometry import Point

CRS = "EPSG:4326"


def small_gdf() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "region": ["alpha", "beta", "gamma"],
            "population": [1200, 3400, 560],
            "geometry": [Point(0.0, 0.0), Point(1.5, 2.5), Point(-3.0, 4.0)],
        },
        crs=CRS,
    )


def assert_geo_result(result, source: gpd.GeoDataFrame) -> None:
    """The load-bearing contract from the user report: validation returns a
    real GeoDataFrame with geometry dtype and CRS intact."""
    assert isinstance(result, gpd.GeoDataFrame), (
        f"validate() returned {type(result).__name__}, not GeoDataFrame"
    )
    assert result.crs == source.crs, f"CRS lost: {result.crs} != {source.crs}"
    assert result.geometry.name == source.geometry.name
    assert len(result) == len(source)
