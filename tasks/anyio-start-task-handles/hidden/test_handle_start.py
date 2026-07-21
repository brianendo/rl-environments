"""Contract: TaskGroup.start(..., return_handle=True) and back-compat.

Shape-agnostic: asserts the flag's documented behavior (handle with
start_value, awaitable for the return value, cancellable) and that the
default path is EXACTLY the old contract (the started value comes back,
not a handle object).
"""
import pytest

from anyio import create_task_group, lowlevel, sleep
from anyio.abc import TaskStatus

pytestmark = pytest.mark.anyio


async def test_start_return_handle_success():
    async def taskfunc(x, y, *, task_status: TaskStatus):
        task_status.started(3)
        await lowlevel.checkpoint()
        return x + y

    async with create_task_group() as tg:
        handle = await tg.start(taskfunc, 4, 5, return_handle=True)
        assert handle.start_value == 3
        assert await handle == 9


async def test_start_return_handle_none_start_value():
    async def taskfunc(*, task_status: TaskStatus):
        task_status.started()
        await lowlevel.checkpoint()
        return "done"

    async with create_task_group() as tg:
        handle = await tg.start(taskfunc, return_handle=True)
        assert handle.start_value is None
        assert await handle == "done"


async def test_start_return_handle_cancel():
    async def taskfunc(*, task_status: TaskStatus):
        task_status.started(3)
        await sleep(10)
        pytest.fail("task was not cancelled")

    async with create_task_group() as tg:
        handle = await tg.start(taskfunc, return_handle=True)
        handle.cancel()
        await handle.wait()
        assert handle.start_value == 3


async def test_start_default_still_returns_started_value():
    async def taskfunc(*, task_status: TaskStatus):
        task_status.started("the value")
        await lowlevel.checkpoint()
        return "not this"

    async with create_task_group() as tg:
        value = await tg.start(taskfunc)
        assert value == "the value"


async def test_start_explicit_false_same_as_default():
    async def taskfunc(*, task_status: TaskStatus):
        task_status.started(11)
        await lowlevel.checkpoint()

    async with create_task_group() as tg:
        value = await tg.start(taskfunc, return_handle=False)
        assert value == 11
