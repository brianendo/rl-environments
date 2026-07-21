# Generic models emit a broken JSON schema for their typed extra fields

From: platform-schemas
Priority: high

We generate JSON Schema from our pydantic models to publish API contracts and
drive downstream codegen. Several of our models are **generic** and declare a
typed "extras" bag so callers can attach parametrized ad-hoc fields, e.g.:

```python
from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

class Envelope(BaseModel, Generic[T], extra="allow"):
    __pydantic_extra__: dict[str, T]
```

When we parametrize the model and ask for its schema, the extra-field type is
**lost**:

```python
Envelope[int].model_json_schema()["additionalProperties"]
# we get:  {}
# we expected the concrete type, i.e.:  {"type": "integer"}
```

The generated schema is empty/untyped for the extras where it should reflect
the concrete parametrization. This started after we upgraded pydantic. It
breaks our published contracts and the codegen that consumes them — every
consumer of a parametrized generic model now sees untyped extras.

Please investigate and fix it so a parametrized generic model's typed extra
fields are represented with their concrete type. Add a regression test that
fails on today's code and passes once fixed.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself (`pip install -e .`
  pulls the pinned `pydantic-core` wheel; no compilation needed).
- Not all tasks are solvable by reading source code alone.
