"""Stand-in agent-authored tests accompanying the second-valid implementation
in qa/qa.py (installed as tests/test_start_task_handles.py). Behavioral only —
kept independent of the hidden suite's wording, and of any name-derivation or
internal-structure details."""
import pytest

from anyio import create_task_group, lowlevel, sleep
from anyio.abc import TaskStatus

pytestmark = pytest.mark.anyio


@pytest.fixture(
    params=[
        pytest.param(("asyncio", {}), id="asyncio"),
        pytest.param(("trio", {}), id="trio"),
    ]
)
def anyio_backend(request):
    return request.param


async def test_spawned_task_result_via_handle():
    async def compute():
        await lowlevel.checkpoint()
        return 123

    async with create_task_group() as tg:
        handle = tg.start_soon(compute)
        assert await handle == 123


async def test_started_value_rides_on_handle():
    async def svc(*, task_status: TaskStatus):
        task_status.started(8080)
        await sleep(0.01)
        return "stopped"

    async with create_task_group() as tg:
        handle = await tg.start(svc, return_handle=True)
        assert handle.start_value == 8080
        assert await handle == "stopped"


async def test_start_without_flag_is_unchanged():
    async def svc(*, task_status: TaskStatus):
        task_status.started("addr")
        await lowlevel.checkpoint()

    async with create_task_group() as tg:
        assert await tg.start(svc) == "addr"


async def test_sync_bridge_callable():
    async def body():
        await lowlevel.checkpoint()
        return "ran"

    def bridge(*, task_status: TaskStatus):
        task_status.started("ready")
        return body()

    async with create_task_group() as tg:
        assert await tg.start(bridge) == "ready"
