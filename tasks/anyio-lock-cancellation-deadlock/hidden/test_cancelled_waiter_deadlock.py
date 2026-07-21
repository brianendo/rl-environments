"""Hidden fail2pass checkpoint — cancelled-waiter stranding on the asyncio
backend (upstream anyio PR #1145), verifier-owned.

Contract (behavioral only): after a waiter on a Lock/Semaphore is cancelled
and the holder releases, a subsequent acquire must succeed promptly — it
must never be stranded behind the cancelled waiter's queue entry. The
upstream test's `statistics().tasks_waiting == 0` assertion is deliberately
NOT graded: it pins eager pruning at release time (oracle shape); a fix
that prunes lazily but still wakes live waiters passes here.

Runs on the asyncio backend (where the bug lives; trio is unaffected).
"""
import pytest

from anyio import Lock, Semaphore, create_task_group, fail_after
from anyio import wait_all_tasks_blocked


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_lock_acquire_succeeds_after_cancelled_waiter():
    lock = Lock()
    lock.acquire_nowait()
    async with create_task_group() as tg:
        waiter = tg.create_task(lock.acquire())
        await wait_all_tasks_blocked()
        waiter.cancel()
        lock.release()
        with fail_after(3):
            await lock.acquire()
        lock.release()


@pytest.mark.anyio
async def test_semaphore_acquire_succeeds_after_cancelled_waiter():
    semaphore = Semaphore(1, max_value=1)
    semaphore.acquire_nowait()
    async with create_task_group() as tg:
        waiter = tg.create_task(semaphore.acquire())
        await wait_all_tasks_blocked()
        waiter.cancel()
        semaphore.release()
        with fail_after(3):
            await semaphore.acquire()
        semaphore.release()
