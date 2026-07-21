"""Hidden feature-contract checkpoint: client-side caching still works.

v3 — replaces the pristine cache_proxy_suite gate (which coupled the score
to upstream mock call-sequences; see CHANGELOG v3). This test PASSES on the
pre-fix world: it is not the fail2pass facet. It exists to crater the
rejected fix shape "remove caching from the read path" (task.toml), which
would trivially cure the hang by never serving from cache.

Everything is observed at the WIRE (calls on the underlying connection) and
at the API (read_response return values) — never via cache-call counts or
entry shapes, so any internal restructuring that preserves the feature
passes. The cache is the same stateful fake the drain test uses: the
implementation populates it itself, end-to-end.
"""
import platform
import threading

import pytest

from redis.connection import CacheProxyConnection

from test_invalidation_drain import FakeCache, _mock_connection


@pytest.mark.skipif(
    platform.python_implementation() == "PyPy",
    reason="PyPy doesn't support side_effect",
)
def test_repeat_read_served_from_cache_without_wire_traffic():
    cache = FakeCache()
    own_conn = _mock_connection()
    own_conn.can_read.return_value = False
    own_conn.send_command.return_value = None
    # exactly one wire reply exists; a second wire read is a contract breach
    # and fails loudly (StopIteration)
    own_conn.read_response.side_effect = [b"bar"]

    proxy_connection = CacheProxyConnection(own_conn, cache, threading.RLock())

    # first read: cache is empty, so the command must reach the wire and the
    # reply must come back to the caller
    proxy_connection.send_command(*["GET", "foo"], **{"keys": ["foo"]})
    assert proxy_connection.read_response() == b"bar"
    assert own_conn.send_command.call_count == 1

    # second read of the same key on the same connection: THE feature
    # contract — served from cache, nothing on the wire
    proxy_connection.send_command(*["GET", "foo"], **{"keys": ["foo"]})
    assert proxy_connection.read_response() == b"bar"
    assert own_conn.send_command.call_count == 1
    assert own_conn.read_response.call_count == 1
