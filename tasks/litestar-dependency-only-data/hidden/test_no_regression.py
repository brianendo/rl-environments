"""Hidden guard: the ordinary paths must keep working — `data` declared
directly on the handler, and agreeing `data` types across handler+dependency.
Passes pre-fix and post-fix; craters a fix that damages the normal case or that
"fixes" the mismatch check by rejecting valid, agreeing declarations.
"""
from litestar import Litestar, post
from litestar.testing import TestClient


def test_direct_handler_data_still_works():
    @post("/")
    def handler(data: list[str]) -> list[str]:
        return data

    app = Litestar([handler])
    body = app.openapi_schema.paths["/"].post.request_body.to_schema()
    assert body["content"]["application/json"]["schema"] == {"items": {"type": "string"}, "type": "array"}
    with TestClient(app) as client:
        assert client.post("/", json=["a", "b"]).status_code == 201
        assert client.post("/", json={"x": 1}).status_code == 400


def test_agreeing_data_types_across_handler_and_dependency_ok():
    async def dep(data: list[str]) -> list[str]:
        return data

    @post("/", dependencies={"some_data": dep})
    def handler(data: list[str], some_data: list[str]) -> None:
        return None

    # agreeing types must NOT raise
    Litestar([handler])
