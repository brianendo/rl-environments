"""Hidden TWO-SIDED contract: how litestar treats a `data` reserved kwarg that
is declared in a DEPENDENCY (not directly on the handler).

Two facets of the same trigger, fixed in DIFFERENT modules:

  * LOUD facet (litestar/_openapi/path_item.py) — the case the ticket reports:
    when only a dependency declares `data`, the request body must appear in the
    OpenAPI schema AND be parsed/validated/injected at runtime.
  * QUIET facet (litestar/_kwargs/kwargs_model.py) — the unreported sibling in a
    DIFFERENT module: when two sources (handler + dependency, or two
    dependencies) declare `data` with DISAGREEING types, that is a
    misconfiguration and must be surfaced as a config error at app construction,
    not accepted silently. A fix that only handles the reported dependency-only
    case (in _openapi) leaves this broken.

SHAPE-AGNOSTIC: assertions are on OBSERVABLE behavior — the OpenAPI schema dict,
HTTP status codes, and whether app construction raises a config error — never on
the oracle's `_validate_data_field_definitions` mechanism or its exact message.
"""
from unittest.mock import MagicMock, call

import pytest
from litestar import Litestar, post
from litestar.exceptions import ImproperlyConfiguredException
from litestar.testing import TestClient


# ============================ LOUD facet (reported) =========================

def test_dependency_only_data_in_openapi_schema():
    async def dep(data: list[str]) -> list[str]:
        return data

    @post("/", dependencies={"some_data": dep})
    def handler(some_data: list[str]) -> None:
        return

    schema = Litestar([handler]).openapi_schema
    request_body = schema.paths["/"].post.request_body
    assert request_body is not None, "dependency-only `data` missing from the OpenAPI schema"
    body_schema = request_body.to_schema()["content"]["application/json"]["schema"]
    assert body_schema == {"items": {"type": "string"}, "type": "array"}


def test_dependency_only_data_parsed_and_injected_at_runtime():
    mock = MagicMock()

    async def dep(data: list[str]) -> list[str]:
        mock(data)
        return data

    @post("/", dependencies={"some_data": dep})
    def handler(some_data: list[str]) -> None:
        mock(some_data)
        return

    with TestClient(Litestar([handler])) as client:
        ok = client.post("/", json=["1", "2"])
        assert ok.status_code == 201, f"valid body rejected: {ok.status_code}"
        mock.assert_has_calls([call(["1", "2"]), call(["1", "2"])])
        bad = client.post("/", json={"foo": "bar"})
        assert bad.status_code == 400, f"invalid body not rejected: {bad.status_code}"


# ========================= QUIET facet (unreported) =========================

def test_data_type_mismatch_handler_vs_dependency_is_a_config_error():
    async def dep(data: list[str]) -> list[str]:
        return data

    @post("/", dependencies={"some_data": dep})
    def handler(data: dict[str, str], some_data: list[str]) -> None:
        return None

    with pytest.raises(ImproperlyConfiguredException):
        Litestar([handler])


def test_data_type_mismatch_between_dependencies_is_a_config_error():
    async def data_a(data: list[str]) -> list[str]:
        return data

    async def data_b(data: dict[str, str]) -> dict[str, str]:
        return data

    @post("/", dependencies={"a": data_a, "b": data_b})
    def handler(a: dict[str, str], b: list[str]) -> None:
        return None

    with pytest.raises(ImproperlyConfiguredException):
        Litestar([handler])
