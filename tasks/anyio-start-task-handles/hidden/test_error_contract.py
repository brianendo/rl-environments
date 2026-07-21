"""Contract: consistent, backend-identical error behavior.

- a callable that does not produce a coroutine -> TypeError explaining that
  the return value is not a coroutine object, THE SAME WAY on asyncio and
  trio (the old trio path said "appears to be synchronous" instead)
- spawning on an inactive group -> RuntimeError, unchanged from today

NB: no test/helper name here may contain the word "coroutine" — backend
error messages embed the callable's qualname, which would make the match
vacuous (it did, in v0 of this file).
"""
import pytest

from anyio import create_task_group
from anyio.abc import TaskStatus

pytestmark = pytest.mark.anyio

WRONG_RETURN = "is not a coroutine object"


def _bad_target(*, task_status: TaskStatus = None):  # type: ignore[assignment]
    if task_status is not None:
        task_status.started("hello")
    return None


async def test_start_rejects_wrong_return():
    with pytest.RaisesGroup(pytest.RaisesExc(TypeError, match=WRONG_RETURN)):
        async with create_task_group() as tg:
            await tg.start(_bad_target)  # type: ignore[arg-type]


async def test_start_soon_rejects_wrong_return():
    def plain():
        return 42

    with pytest.RaisesGroup(pytest.RaisesExc(TypeError, match=WRONG_RETURN)):
        async with create_task_group() as tg:
            tg.start_soon(plain)  # type: ignore[arg-type]


async def test_start_on_inactive_group():
    async def taskfunc(*, task_status: TaskStatus):
        task_status.started()

    async with create_task_group() as tg:
        pass

    with pytest.raises(RuntimeError, match="not active"):
        await tg.start(taskfunc)


async def test_start_soon_on_inactive_group():
    async def taskfunc():
        pass

    async with create_task_group() as tg:
        pass

    with pytest.raises(RuntimeError, match="not active"):
        tg.start_soon(taskfunc)
