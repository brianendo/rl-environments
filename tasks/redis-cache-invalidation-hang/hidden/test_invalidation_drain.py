"""Hidden fail2pass checkpoint for the invalidated-during-drain hang
(upstream redis-py issue #3600 / PR #4014).

v2 — behavioral contract only, verified against three fix shapes:
the pre-fix code (must FAIL), the upstream oracle re-check (must pass), and
a run-1 agent fix that restructured the flow with an in-use guard and a
single initial cache read (must pass; v1's call-sequence mocks unfairly
rejected it — see CHANGELOG).

The cache is a STATEFUL FAKE (not call-count-coupled mocks): draining the
owning connection's socket deletes the entry, exactly like a real
invalidation push. The only assertion that matters: when the entry is gone
after any drain, the command MUST reach the wire — an early return here is
the reported infinite hang.
"""
import copy
import platform
import threading
from unittest.mock import Mock

import pytest

from redis.cache import CacheEntry, CacheEntryStatus, CacheKey
from redis.connection import CacheProxyConnection, ConnectionInterface
from redis.credentials import UsernamePasswordCredentialProvider
from redis.event import EventDispatcher


class FakeCache:
    """Duck-typed stand-in for CacheInterface backed by a real dict, so any
    number/order of get()/set()/delete calls behaves like a real cache."""

    def __init__(self):
        self.store = {}

    @staticmethod
    def _k(cache_key):
        return tuple(cache_key.redis_args)

    def is_cachable(self, cache_key) -> bool:
        return True

    def get(self, cache_key):
        return self.store.get(self._k(cache_key))

    def set(self, entry) -> bool:
        self.store[self._k(entry.cache_key)] = entry
        return True

    def delete_by_cache_keys(self, cache_keys) -> list:
        return [self.store.pop(self._k(k), None) is not None for k in cache_keys]

    def delete_by_redis_keys(self, redis_keys) -> list:
        doomed = [k for k, e in self.store.items()
                  if any(rk in e.cache_key.redis_keys for rk in redis_keys)]
        for k in doomed:
            del self.store[k]
        return [True] * len(doomed)

    def flush(self) -> int:
        n = len(self.store)
        self.store.clear()
        return n

    def get_keys(self, connection):
        return [e.cache_key for e in self.store.values()
                if e.connection_ref is connection]


def _mock_connection():
    connection = Mock(spec=ConnectionInterface)
    connection.host = "127.0.0.1"
    connection.port = 6379
    connection.retry = "mock"
    connection.db = 0
    connection.credential_provider = UsernamePasswordCredentialProvider()
    connection._event_dispatcher = Mock(spec=EventDispatcher)
    return connection


@pytest.mark.skipif(
    platform.python_implementation() == "PyPy",
    reason="PyPy doesn't support side_effect",
)
def test_command_reaches_wire_when_entry_invalidated_during_drain():
    cache = FakeCache()
    own_conn = _mock_connection()
    own_conn.can_read.return_value = False
    own_conn.send_command.return_value = None

    another_conn = copy.deepcopy(own_conn)
    # neutralize Mock auto-attribute truthiness for fixes that track pool
    # checkout state: the owning connection is genuinely idle in this scenario
    another_conn._in_use = False
    own_conn._in_use = True

    cache_key = CacheKey(command="GET", redis_keys=("foo",), redis_args=("GET", "foo"))
    cache.set(
        CacheEntry(
            cache_key=cache_key,
            cache_value=b"bar",
            status=CacheEntryStatus.VALID,
            connection_ref=another_conn,
        )
    )

    # the drain: one pending push on the owning connection, and reading it
    # processes an invalidation that deletes THIS entry from the shared cache
    another_conn.can_read.side_effect = [True, False]

    def _process_invalidation(*args, **kwargs):
        cache.delete_by_redis_keys(["foo"])

    another_conn.read_response.side_effect = _process_invalidation

    proxy_connection = CacheProxyConnection(own_conn, cache, threading.RLock())
    proxy_connection.send_command(*["GET", "foo"], **{"keys": ["foo"]})

    # THE contract (issue #3600): the entry is gone, so the command must have
    # been sent over the wire. Returning early here leaves read_response
    # blocking forever on a socket that will never carry a reply.
    own_conn.send_command.assert_called_once_with("GET", "foo", keys=["foo"])


@pytest.mark.skipif(
    platform.python_implementation() == "PyPy",
    reason="PyPy doesn't support side_effect",
)
def test_cached_reply_still_served_when_entry_survives():
    """Guard against over-correction: if nothing invalidates the entry, the
    cached value may be served and the wire send is NOT required — but if the
    fix chooses to send anyway (e.g. it declines to drain), that is also
    acceptable. What is NOT acceptable is corrupting the cache entry."""
    cache = FakeCache()
    own_conn = _mock_connection()
    own_conn.can_read.return_value = False
    own_conn.send_command.return_value = None

    another_conn = copy.deepcopy(own_conn)
    another_conn._in_use = False
    own_conn._in_use = True
    another_conn.can_read.return_value = False

    cache_key = CacheKey(command="GET", redis_keys=("foo",), redis_args=("GET", "foo"))
    entry = CacheEntry(
        cache_key=cache_key,
        cache_value=b"bar",
        status=CacheEntryStatus.VALID,
        connection_ref=another_conn,
    )
    cache.set(entry)

    proxy_connection = CacheProxyConnection(own_conn, cache, threading.RLock())
    proxy_connection.send_command(*["GET", "foo"], **{"keys": ["foo"]})

    surviving = cache.get(cache_key)
    if own_conn.send_command.call_count == 0:
        # served from cache: the entry must still be intact and valid
        assert surviving is not None
        assert surviving.status == CacheEntryStatus.VALID
        assert surviving.cache_value == b"bar"
