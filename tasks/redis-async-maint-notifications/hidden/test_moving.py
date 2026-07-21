"""Contract: MOVING pushes — reconnect marking, temporary address, and the
wire-observable reconnect target (same semantics as the sync twin).
"""
from conftest import RELAXED_TIMEOUT, make_client

from _async_wire import DEFAULT_HOST, MOVED_HOST
from redis.maint_notifications import MaintenanceState


async def test_moving_marks_reconnect_and_updates_address(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_moving", "v")
        conn = client.connection
        assert conn.maintenance_state == MaintenanceState.MOVING
        assert conn.host == MOVED_HOST
        assert conn.socket_timeout == RELAXED_TIMEOUT
        assert conn.socket_connect_timeout == RELAXED_TIMEOUT
    finally:
        await client.aclose()


async def test_moving_none_keeps_address_relaxes_timeouts(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_moving_none", "v")
        conn = client.connection
        assert conn.maintenance_state == MaintenanceState.MOVING
        assert conn.host == DEFAULT_HOST
        assert conn.socket_timeout == RELAXED_TIMEOUT
    finally:
        await client.aclose()


async def test_reconnect_after_moving_targets_new_address(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_moving", "v")
        conn = client.connection
        await conn.disconnect()
        await conn.connect()
        assert wire.connect_targets()[-1][0] == MOVED_HOST
    finally:
        await client.aclose()
