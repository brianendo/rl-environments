"""Contract: pool-level maintenance propagation — after a MOVING notification,
new connections created by the pool during the maintenance window are set up
against the temporary endpoint with relaxed timeouts (sync-twin semantics).
"""
from conftest import RELAXED_TIMEOUT, enabled_config, make_client  # noqa: F401

from _async_wire import MOVED_HOST


async def test_new_pool_connection_during_moving_uses_tmp_endpoint(
    wire, enabled_config
):
    client = make_client(enabled_config, single_connection_client=False)
    try:
        await client.set("key_receive_moving", "v")

        pool = client.connection_pool
        conn = await pool.get_connection()
        try:
            await conn.connect()
            assert wire.connect_targets()[-1][0] == MOVED_HOST
            assert conn.socket_timeout == RELAXED_TIMEOUT
        finally:
            await pool.release(conn)
    finally:
        await client.aclose()
