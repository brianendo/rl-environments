"""Contract: start() accepts a synchronous callable that signals readiness
before returning a coroutine — on BOTH backends — and double-started raises.
"""
import pytest

from anyio import create_task_group, lowlevel
from anyio.abc import TaskStatus

pytestmark = pytest.mark.anyio


async def _work(result):
    await lowlevel.checkpoint()
    return result


def _wrapper(*, task_status: TaskStatus):
    task_status.started(5)
    return _work(8)


async def test_sync_wrapper_default_path():
    async with create_task_group() as tg:
        value = await tg.start(_wrapper)
        assert value == 5


async def test_sync_wrapper_with_handle():
    async with create_task_group() as tg:
        handle = await tg.start(_wrapper, return_handle=True)
        assert handle.start_value == 5
        assert await handle == 8


async def test_sync_wrapper_started_twice_raises():
    def wrapper(*, task_status: TaskStatus):
        task_status.started()
        task_status.started()
        return _work(None)

    async with create_task_group() as tg:
        with pytest.raises(RuntimeError, match="twice"):
            await tg.start(wrapper)
