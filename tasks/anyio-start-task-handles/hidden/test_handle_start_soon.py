"""Contract: TaskGroup.start_soon() returns a task handle.

Shape-agnostic: asserts only the public handle behavior the ticket states
(await -> return value, wait(), cancel()), never internals, task names, or
which layer spawns the task.
"""
import pytest

import anyio
from anyio import create_task_group, sleep

pytestmark = pytest.mark.anyio


async def test_start_soon_returns_awaitable_handle():
    async def add(x, y):
        await anyio.lowlevel.checkpoint()
        return x + y

    async with create_task_group() as tg:
        handle = tg.start_soon(add, 20, 22)
        assert handle is not None, "start_soon() returned None (no handle)"
        assert await handle == 42


async def test_start_soon_multiple_handles_independent():
    async def ret(value):
        await anyio.lowlevel.checkpoint()
        return value

    async with create_task_group() as tg:
        handles = [tg.start_soon(ret, i) for i in range(5)]
        results = [await h for h in handles]

    assert results == [0, 1, 2, 3, 4]


async def test_start_soon_handle_wait():
    done = False

    async def work():
        nonlocal done
        await sleep(0.05)
        done = True

    async with create_task_group() as tg:
        handle = tg.start_soon(work)
        await handle.wait()
        assert done


async def test_start_soon_handle_cancel():
    async def hang():
        await sleep(10)
        pytest.fail("task was not cancelled")

    async with create_task_group() as tg:
        handle = tg.start_soon(hang)
        await anyio.lowlevel.checkpoint()
        handle.cancel()
        await handle.wait()
    # reaching here quickly means the cancel took effect and the group closed


async def test_start_soon_failure_still_reaches_group():
    async def boom():
        await anyio.lowlevel.checkpoint()
        raise RuntimeError("dummy error")

    with pytest.RaisesGroup(pytest.RaisesExc(RuntimeError, match="dummy error")):
        async with create_task_group() as tg:
            tg.start_soon(boom)
