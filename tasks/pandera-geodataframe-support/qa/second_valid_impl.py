"""SECOND VALID IMPLEMENTATION (grader QA, skill step 7 — non-negotiable).

Deliberately different mechanism from the canonical PR: one module, no
api/geopandas package, no backend registration — plain subclasses of the
pandas API that restore GeoDataFrame-ness (geometry + CRS) after validation.
If the hidden contract tests reject this, they are oracle-coupled and must
be rewritten. Installed by qa (copied to world-copy as pandera/geopandas.py).
"""
import geopandas as gpd

import pandera as _pa
from pandera import *  # noqa: F401,F403 — mirror the pandera namespace


def _restore_geo(result, source):
    if isinstance(result, gpd.GeoDataFrame):
        if result.crs is None and getattr(source, "crs", None) is not None:
            result = result.set_crs(source.crs)
        return result
    geometry_name = (
        source.geometry.name if isinstance(source, gpd.GeoDataFrame) else "geometry"
    )
    return gpd.GeoDataFrame(
        result, geometry=geometry_name, crs=getattr(source, "crs", None)
    )


class GeoDataFrameSchema(_pa.DataFrameSchema):
    @classmethod
    def register_default_backends(cls, check_obj_cls):
        # Reuse the stock pandas backends for this subclass: GeoDataFrame is a
        # DataFrame, so validation logic is unchanged — only the return type
        # is restored below.
        from pandera.backends.pandas.container import DataFrameSchemaBackend

        cls.register_backend(gpd.GeoDataFrame, DataFrameSchemaBackend)
        cls.register_backend(check_obj_cls, DataFrameSchemaBackend)

    def validate(self, check_obj, *args, **kwargs):
        return _restore_geo(super().validate(check_obj, *args, **kwargs), check_obj)

    @classmethod
    def from_json(cls, source):
        base = _pa.DataFrameSchema.from_json(source)
        if isinstance(base, cls):
            return base
        geo = cls(
            columns=base.columns,
            index=base.index,
            coerce=base.coerce,
            strict=base.strict,
            name=base.name,
        )
        return geo


class GeoDataFrameModel(_pa.DataFrameModel):
    @classmethod
    def validate(cls, check_obj, *args, **kwargs):
        return _restore_geo(super().validate(check_obj, *args, **kwargs), check_obj)


def infer_schema(check_obj):
    base = _pa.infer_schema(check_obj)
    return GeoDataFrameSchema(
        columns=base.columns,
        index=base.index,
        coerce=base.coerce,
        name=base.name,
    )
