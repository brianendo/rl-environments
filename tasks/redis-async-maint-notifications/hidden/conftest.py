import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _async_wire import DEFAULT_HOST, DEFAULT_PORT, Wire  # noqa: E402

from redis.maint_notifications import MaintNotificationsConfig  # noqa: E402

RELAXED_TIMEOUT = 30


@pytest.fixture
def wire():
    with Wire() as w:
        yield w


@pytest.fixture
def enabled_config():
    return MaintNotificationsConfig(enabled=True, relaxed_timeout=RELAXED_TIMEOUT)


def make_client(config=None, protocol=3, **kwargs):
    import redis.asyncio as redis_async

    client_kwargs = dict(
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        protocol=protocol,
        single_connection_client=True,
    )
    if config is not None:
        client_kwargs["maint_notifications_config"] = config
    client_kwargs.update(kwargs)
    return redis_async.Redis(**client_kwargs)
