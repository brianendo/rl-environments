"""Contract: maintenance-notifications handshake on the async client.

With an enabled config on a RESP3 connection, connection setup must issue
CLIENT MAINT_NOTIFICATIONS; disabled config must not; RESP2 client with no
config must connect fine without it.
"""
from conftest import make_client

from _async_wire import DEFAULT_HOST, DEFAULT_PORT


async def test_enabled_config_sends_handshake(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        assert await client.set("plain_key", "v")
    finally:
        await client.aclose()
    assert wire.sessions, "no connection was opened"
    assert b"MAINT_NOTIFICATIONS" in wire.sessions[0].all_sent()
    assert wire.connect_targets()[0] == (DEFAULT_HOST, DEFAULT_PORT)


async def test_disabled_config_sends_no_handshake(wire):
    from redis.maint_notifications import MaintNotificationsConfig

    client = make_client(MaintNotificationsConfig(enabled=False))
    try:
        assert await client.set("plain_key", "v")
    finally:
        await client.aclose()
    assert b"MAINT_NOTIFICATIONS" not in wire.sessions[0].all_sent()


async def test_resp2_without_config_still_works(wire):
    client = make_client(config=None, protocol=2)
    try:
        assert await client.set("plain_key", "v")
        assert await client.get("hello") == b"world"
    finally:
        await client.aclose()
    assert b"MAINT_NOTIFICATIONS" not in wire.sessions[0].all_sent()
