"""Wire-level async harness: a scripted RESP3 'server' behind a patched
asyncio.open_connection.

Shape-agnostic by construction: tests drive a REAL redis.asyncio client /
connection through the real parser stack; the only fake is the wire. The
response scripting (HELLO map, push frames triggered by key names) is ported
from the sync suite's MockSocket — it is protocol, not mechanism. Assertions
in the tests stick to the sync twin's public maintenance surface (the ticket
pins parity) plus wire observables (bytes sent, connect targets).
"""
from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

DEFAULT_HOST = "12.45.34.56"
DEFAULT_PORT = 6379
MOVED_HOST = "1.2.3.4"
MOVED_PORT = 6380
MOVING_TTL = 10

HELLO_RESPONSE = (
    b"%7\r\n$6\r\nserver\r\n$5\r\nredis\r\n$7\r\nversion\r\n$5\r\n7.4.0\r\n"
    b"$5\r\nproto\r\n:3\r\n$2\r\nid\r\n:1\r\n$4\r\nmode\r\n$10\r\nstandalone\r\n"
    b"$4\r\nrole\r\n$6\r\nmaster\r\n$7\r\nmodules\r\n*0\r\n"
)
HELLO_RESP2 = (
    b"*14\r\n$6\r\nserver\r\n$5\r\nredis\r\n$7\r\nversion\r\n$5\r\n7.4.0\r\n"
    b"$5\r\nproto\r\n:2\r\n$2\r\nid\r\n:1\r\n$4\r\nmode\r\n$10\r\nstandalone\r\n"
    b"$4\r\nrole\r\n$6\r\nmaster\r\n$7\r\nmodules\r\n*0\r\n"
)

MIGRATING_PUSH = b">3\r\n$9\r\nMIGRATING\r\n:1\r\n:10\r\n"
MIGRATED_PUSH = b">2\r\n$8\r\nMIGRATED\r\n:1\r\n"
FAILING_OVER_PUSH = b">3\r\n$12\r\nFAILING_OVER\r\n:1\r\n:10\r\n"
FAILED_OVER_PUSH = b">2\r\n$11\r\nFAILED_OVER\r\n:1\r\n"
MOVING_PUSH = (
    f">4\r\n$6\r\nMOVING\r\n:1\r\n:{MOVING_TTL}\r\n"
    f"+{MOVED_HOST}:{MOVED_PORT}\r\n".encode()
)
MOVING_NONE_PUSH = f">4\r\n$6\r\nMOVING\r\n:1\r\n:{MOVING_TTL}\r\n_\r\n".encode()

KEY_PUSHES = [
    (b"key_receive_moving_none", MOVING_NONE_PUSH),
    (b"key_receive_moving", MOVING_PUSH),
    (b"key_receive_migrating", MIGRATING_PUSH),
    (b"key_receive_migrated", MIGRATED_PUSH),
    (b"key_receive_failing_over", FAILING_OVER_PUSH),
    (b"key_receive_failed_over", FAILED_OVER_PUSH),
]


class ScriptedServer:
    """Byte-level command->response scripting shared by every fake session."""

    def respond(self, data: bytes) -> bytes:
        if b"HELLO" in data:
            return HELLO_RESP2 if b"HELLO 2" in data or b"HELLO\r\n$1\r\n2" in data \
                else HELLO_RESPONSE
        if b"SET" in data:
            for key, push in KEY_PUSHES:
                if key in data:
                    return push + b"+OK\r\n"
            return b"+OK\r\n"
        if b"GET" in data:
            return b"$5\r\nworld\r\n"
        # CLIENT MAINT_NOTIFICATIONS / SETINFO / anything else
        return b"+OK\r\n"


class FakeWriter:
    """Just enough asyncio.StreamWriter surface for redis.asyncio."""

    def __init__(self, session: "WireSession"):
        self._session = session
        self.transport = MagicMock()
        fake_sock = MagicMock()
        fake_sock.getpeername.return_value = (session.host, session.port)
        fake_sock.fileno.return_value = 99
        fake_sock.gettimeout.return_value = None
        self.transport.get_extra_info.side_effect = (
            lambda name, default=None: fake_sock if name == "socket"
            else (session.host, session.port) if name == "peername" else default
        )
        self._closing = False

    def write(self, data: bytes) -> None:
        self._session.sent.append(bytes(data))
        self._session.reader.feed_data(self._session.server.respond(bytes(data)))

    def writelines(self, lines) -> None:
        for line in lines:
            self.write(line)

    async def drain(self) -> None:
        pass

    def get_extra_info(self, name, default=None):
        return self.transport.get_extra_info(name, default)

    def close(self) -> None:
        self._closing = True
        self._session.reader.feed_eof()

    def is_closing(self) -> bool:
        return self._closing

    async def wait_closed(self) -> None:
        pass


class WireSession:
    def __init__(self, server: ScriptedServer, host: str, port: int):
        self.server = server
        self.host = host
        self.port = port
        self.sent: list[bytes] = []
        self.reader = asyncio.StreamReader()
        self.writer = FakeWriter(self)

    def all_sent(self) -> bytes:
        return b"".join(self.sent)


class Wire:
    """Patches asyncio.open_connection; records every session + target."""

    def __init__(self):
        self.server = ScriptedServer()
        self.sessions: list[WireSession] = []
        self._patcher = None

    def connect_targets(self) -> list[tuple[str, int]]:
        return [(s.host, s.port) for s in self.sessions]

    async def _open_connection(self, host=None, port=None, **kwargs):
        session = WireSession(self.server, host, port)
        self.sessions.append(session)
        return session.reader, session.writer

    def __enter__(self) -> "Wire":
        self._patcher = patch("asyncio.open_connection", self._open_connection)
        self._patcher.start()
        return self

    def __exit__(self, *exc) -> None:
        self._patcher.stop()
