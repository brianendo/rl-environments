"""Hidden fail2pass checkpoints — event-dispatcher contracts after a broker
reconnect (upstream celery #10273 → PRs #10277 + #10280), verifier-owned.

Contracts (behavioral, shape-agnostic):
  B. A dispatcher whose producer was torn down by close() must treat send()
     as a harmless no-op — no AttributeError, nothing buffered. (Stale
     heartbeat timers keep firing into old dispatchers after reconnect.)
  C. Entries buffered while the broker is unreachable must not retain
     exception objects (each retained exc pins its traceback frames —
     the reported multi-hundred-MiB leak), AND flush() must still replay
     the buffer once the producer recovers. The upstream fix stores
     2-tuples; any shape that retains no exception and still replays
     passes (asserted via isinstance scan, not tuple arity).
"""
from unittest.mock import Mock

import pytest
from celery import Celery


class RecordingProducer:
    """Minimal producer stand-in: optionally raises on publish, records
    successful publishes. Duck-types what Dispatcher.publish uses."""

    def __init__(self, connection):
        self.connection = connection
        self.channel = Mock(name="channel")
        self.raise_on_publish = False
        self.published = []

    def publish(self, msg, *args, **kwargs):
        if self.raise_on_publish:
            raise KeyError("simulated publish failure (broker unreachable)")
        self.published.append(msg)


@pytest.fixture()
def app():
    return Celery(set_as_current=False)


def _dispatcher(app, producer):
    connection = Mock(name="connection")
    connection.transport.driver_type = "amqp"
    eventer = app.events.Dispatcher(
        connection, enabled=False, buffer_while_offline=True
    )
    eventer.producer = producer
    eventer.enabled = True
    return eventer


def test_send_after_close_is_a_harmless_noop(app):
    connection = Mock(name="connection")
    connection.transport.driver_type = "amqp"
    eventer = app.events.Dispatcher(
        connection, enabled=False, buffer_while_offline=True
    )
    # reconnect teardown: producer gone, but stale timers still fire send()
    eventer.enabled = True
    eventer.producer = None

    eventer.send("worker-heartbeat")  # must not raise

    assert len(eventer._outbound_buffer) == 0, (
        "send() with no producer buffered garbage instead of no-opping; "
        "every stale heartbeat tick grows the buffer"
    )


def test_offline_buffer_retains_no_exception_objects(app):
    producer = RecordingProducer(connection=Mock(name="conn"))
    producer.raise_on_publish = True
    eventer = _dispatcher(app, producer)

    eventer.send("task-received", uuid=1)

    assert len(eventer._outbound_buffer) == 1
    entry = eventer._outbound_buffer[0]
    retained = [x for x in entry if isinstance(x, BaseException)]
    assert not retained, (
        f"buffered entry retains exception object(s) {retained}; each one "
        "pins its traceback frames for the life of the buffer — the "
        "reported worker memory leak"
    )


def test_flush_replays_events_buffered_during_outage(app):
    producer = RecordingProducer(connection=Mock(name="conn"))
    producer.raise_on_publish = True
    eventer = _dispatcher(app, producer)

    for name in ("event-one", "event-two", "event-three"):
        eventer.send(name)
    assert len(eventer._outbound_buffer) == 3

    producer.raise_on_publish = False
    eventer.flush()

    assert len(producer.published) == 3, (
        "flush() failed to replay the offline buffer after the producer "
        "recovered — monitoring silently loses the outage window"
    )
    assert len(eventer._outbound_buffer) == 0
