"""Hidden contract: the TaskRunRecorder's periodic flush must survive a dropped
event and keep persisting subsequent events.

VERIFIED f2p in-container: fails on the pre-fix tree (the exception from a
dropped event propagates out of flush_periodically and kills the never-awaited
periodic task, stranding every later event) and passes with the fix.

Self-contained (constructs the task-run event + memory message inline) so it
runs with `--noconftest`, bypassing prefect's heavy tests/conftest.py chain. The
DB write (record_bulk_task_run_events) is monkeypatched, so no database is
needed. SHAPE-AGNOSTIC: asserts only the observable outcome — after a persist
failure drops one event, a later event is still recorded — never how the loop
handles the exception.
"""
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from prefect.server.services import task_run_recorder
from prefect.server.utilities.messaging.memory import MemoryMessage
from prefect.server.events.schemas.events import ReceivedEvent


def _task_run_event(task_run_id: UUID) -> ReceivedEvent:
    occurred = datetime(2024, 1, 1, tzinfo=timezone.utc)
    return ReceivedEvent(
        occurred=occurred,
        event="prefect.task-run.Pending",
        resource={
            "prefect.resource.id": f"prefect.task-run.{task_run_id}",
            "prefect.resource.name": "my_task",
            "prefect.state-message": "",
            "prefect.state-type": "PENDING",
            "prefect.state-name": "Pending",
            "prefect.state-timestamp": occurred.isoformat(),
            "prefect.orchestration": "client",
        },
        related=[{"prefect.resource.id": "prefect.flow-run.ffffffff-ffff-ffff-ffff-ffffffffffff",
                  "prefect.resource.role": "flow-run"}],
        payload={
            "intended": {"from": None, "to": "PENDING"},
            "initial_state": None,
            "validated_state": {
                "type": "PENDING", "name": "Pending", "message": "hi",
                "state_details": {"pause_reschedule": False, "untrackable_result": False},
                "data": None,
            },
            "task_run": {
                "task_key": "my_task-abc", "dynamic_key": "1",
                "empirical_policy": {"max_retries": 0, "retries": 0, "retry_delay": 0,
                                     "retry_delay_seconds": 0.0},
                "expected_start_time": "2024-01-01T00:00:00Z", "estimated_start_time_delta": 0.1,
                "name": "my_task", "tags": [], "task_inputs": {},
            },
        },
        received=occurred + timedelta(seconds=1),
        follows=None,
        id=uuid4(),
    )


def _message(event: ReceivedEvent) -> MemoryMessage:
    return MemoryMessage(data=event.model_dump_json().encode(), attributes={})


@pytest.mark.asyncio
async def test_periodic_flush_survives_dropped_events(monkeypatch):
    poison_id, good_id = uuid4(), uuid4()
    poison, good = _task_run_event(poison_id), _task_run_event(good_id)
    recorded, attempts = [], [0]

    async def mock_record_bulk(events):
        attempts[0] += 1
        if any(f"prefect.task-run.{poison_id}" == e.resource.id for e in events):
            raise Exception("simulated persistent DB failure")
        recorded.extend(events)

    monkeypatch.setattr(
        "prefect.server.services.task_run_recorder.record_bulk_task_run_events",
        mock_record_bulk,
    )

    # write_batch_size high so message_handler never flushes; only the periodic
    # flush task can persist — so if it dies, nothing after the drop is recorded.
    async with task_run_recorder.consumer(
        write_batch_size=10, flush_every=1, max_persist_retries=0
    ) as handler:
        await handler(_message(poison))
        for _ in range(30):
            await asyncio.sleep(0.3)
            if attempts[0] >= 1:
                break
        assert recorded == [], "poison event should have been dropped, not recorded"

        await handler(_message(good))
        for _ in range(30):
            await asyncio.sleep(0.3)
            if len(recorded) >= 1:
                break
        assert len(recorded) == 1, "periodic flush died — the good event was stranded after a drop"
