"""Hidden guard: the typevar-substitution fix must not break the ordinary,
NON-generic __pydantic_extra__ path (which never had the bug). Passes pre-fix
and post-fix; craters a fix that damages normal extra handling.
"""
import pytest
from pydantic import BaseModel, ValidationError


def test_nongeneric_typed_extra_still_works():
    class M(BaseModel, extra="allow"):
        __pydantic_extra__: "dict[str, int]"

    assert M.model_json_schema()["additionalProperties"] == {"type": "integer"}
    assert M(x="5").model_extra == {"x": 5}
    with pytest.raises(ValidationError):
        M(x="not_an_int")


def test_plain_extra_allow_untyped_still_works():
    class M(BaseModel, extra="allow"):
        pass

    m = M(a=1, b="two")
    assert m.model_extra == {"a": 1, "b": "two"}
