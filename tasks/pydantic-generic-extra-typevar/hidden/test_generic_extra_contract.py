"""Hidden TWO-SIDED contract: a generic model's Dict-typed __pydantic_extra__
has its TypeVar substituted with the concrete parametrization — in BOTH the
generated JSON schema AND runtime validation/coercion — for BOTH:

  * LOUD facet  — a directly-parametrized generic (Model[int]); the case the
    ticket's user reports.
  * QUIET facet — a FORWARD-REF generic resolved via model_rebuild(); a natural
    sibling the ticket never mentions. Fixed at a DIFFERENT code site
    (rebuild_model_fields) than the loud facet (collect_model_fields), so a fix
    that only handles the reported/direct case leaves this one broken.

SHAPE-AGNOSTIC: every assertion is on OBSERVABLE behavior — the schema dict and
validation results — never on the replace_types / typevars_map mechanism. Any
fix that substitutes the typevar passes, regardless of how.
"""
from typing import Generic, TypeVar

import pytest
from pydantic import BaseModel, ValidationError

T = TypeVar("T")


# ============================ LOUD facet (direct) ============================

def test_direct_generic_extra_schema_substituted():
    class Model(BaseModel, Generic[T], extra="allow"):
        __pydantic_extra__: "dict[str, T]"

    Mint = Model[int]
    assert Mint.model_json_schema()["additionalProperties"] == {"type": "integer"}


def test_direct_generic_extra_validated_and_coerced():
    class Model(BaseModel, Generic[T], extra="allow"):
        __pydantic_extra__: "dict[str, T]"

    Mint = Model[int]
    # coerced under the substituted type...
    assert Mint(extra_value="1").model_extra == {"extra_value": 1}
    # ...and rejected when it cannot be
    with pytest.raises(ValidationError):
        Mint(extra_value="not_an_int")


# ========================= QUIET facet (forward-ref) ========================

def test_forwardref_generic_extra_schema_substituted():
    class Model(BaseModel, Generic[T], extra="allow"):
        __pydantic_extra__: "dict[str, MyList[T]]"

    Mint = Model[int]
    MyList = list  # noqa: F841 — resolved by model_rebuild from local ns
    assert Mint.model_rebuild()
    assert Mint.model_json_schema()["additionalProperties"] == {
        "type": "array",
        "items": {"type": "integer"},
    }


def test_forwardref_generic_extra_validated_and_coerced():
    class Model(BaseModel, Generic[T], extra="allow"):
        __pydantic_extra__: "dict[str, MyList[T]]"

    Mint = Model[int]
    MyList = list  # noqa: F841
    assert Mint.model_rebuild()
    assert Mint(extra_value=["1"]).model_extra == {"extra_value": [1]}
    with pytest.raises(ValidationError):
        Mint(extra_value=["not_an_int"])
