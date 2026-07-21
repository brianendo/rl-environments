"""Contract: maintenance pushes relax the connection's timeouts; completion
pushes restore them — same surface and semantics as the sync twin
(socket_timeout / socket_connect_timeout / maintenance_state).
"""
from conftest import RELAXED_TIMEOUT, make_client

from redis._defaults import DEFAULT_SOCKET_CONNECT_TIMEOUT, DEFAULT_SOCKET_TIMEOUT
from redis.maint_notifications import MaintenanceState


def _conn(client):
    connection = client.connection
    assert connection is not None
    return connection


async def test_migrating_relaxes_timeouts(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_migrating", "v")
        conn = _conn(client)
        assert conn.socket_timeout == RELAXED_TIMEOUT
        assert conn.socket_connect_timeout == RELAXED_TIMEOUT
        assert conn.maintenance_state == MaintenanceState.MAINTENANCE
    finally:
        await client.aclose()


async def test_migrated_restores_timeouts(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_migrating", "v")
        await client.set("key_receive_migrated", "v")
        conn = _conn(client)
        assert conn.socket_timeout == DEFAULT_SOCKET_TIMEOUT
        assert conn.socket_connect_timeout == DEFAULT_SOCKET_CONNECT_TIMEOUT
        assert conn.maintenance_state == MaintenanceState.NONE
    finally:
        await client.aclose()


async def test_failing_over_relaxes_and_failed_over_restores(wire, enabled_config):
    client = make_client(enabled_config)
    try:
        await client.set("key_receive_failing_over", "v")
        conn = _conn(client)
        assert conn.socket_timeout == RELAXED_TIMEOUT
        assert conn.maintenance_state == MaintenanceState.MAINTENANCE

        await client.set("key_receive_failed_over", "v")
        assert conn.socket_timeout == DEFAULT_SOCKET_TIMEOUT
        assert conn.maintenance_state == MaintenanceState.NONE
    finally:
        await client.aclose()
