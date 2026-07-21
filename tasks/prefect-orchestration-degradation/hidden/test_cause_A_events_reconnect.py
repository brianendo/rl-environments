"""Cause A contract — the events client must recover its feed after a dropped
connection. If the socket dies while events are unconfirmed (e.g. a server pod
rolls) and nothing else is emitted, the background time-based checkpoint must
reconnect and resend them, instead of pinging the dead connection forever (which
leaves the worker's event feed dark until restart).

Hermetic: reuses prefect's shipped fake-websocket test infra
(prefect.testing.fixtures — Puppeteer/Recorder), no real server. Mechanism-
agnostic: asserts the OBSERVABLE outcome (unconfirmed events drain; a second
connection was made and the event was redelivered), never how reconnect is wired.
"""
import asyncio

import pytest

from prefect.events import Event
from prefect.events.clients import PrefectEventsClient
from prefect.testing.fixtures import Puppeteer, Recorder

pytest_plugins = ["prefect.testing.fixtures"]


@pytest.fixture(autouse=True)
def use_hosted_api_server():
    # override the plugin's autouse fixture that starts a real API server; the
    # in-process fake events_server (Puppeteer) is all this contract needs.
    yield


@pytest.fixture
def example_event_1() -> Event:
    return Event(
        event="marvelous.things.happened",
        resource={"prefect.resource.id": "something-valuable"},
    )


async def test_events_feed_recovers_after_connection_drop(
    events_api_url: str,
    example_event_1: Event,
    recorder: Recorder,
    puppeteer: Puppeteer,
):
    # background checkpoint runs frequently; count-based checkpoint stays out of it
    async with PrefectEventsClient(
        events_api_url, checkpoint_every=1000, checkpoint_interval=0.1
    ) as client:
        # sever the connection server-side the moment the event arrives, before
        # any checkpoint can confirm it
        puppeteer.hard_disconnect_after = example_event_1.id
        await client.emit(example_event_1)
        assert client._unconfirmed_events == [example_event_1]

        # the background checkpoint must notice the dead socket, reconnect, resend
        for _ in range(20):
            await asyncio.sleep(0.1)
            if not client._unconfirmed_events:
                break
        assert len(client._unconfirmed_events) == 0, "event feed stayed dark — never reconnected/resent"

    # received once before the drop, once as a resend, over two connections
    assert recorder.events == [example_event_1, example_event_1]
    assert recorder.connections == 2
