"""Hidden-test conftest: run every contract test on BOTH backends.

The anyio pytest plugin's default anyio_backend fixture is asyncio-only;
the feature's contract is explicitly backend-identical, so override it here.
"""
import pytest


@pytest.fixture(
    params=[
        pytest.param(("asyncio", {}), id="asyncio"),
        pytest.param(("trio", {}), id="trio"),
    ]
)
def anyio_backend(request):
    return request.param
