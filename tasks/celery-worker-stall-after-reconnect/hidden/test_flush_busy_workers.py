"""Hidden fail2pass checkpoint — the AsynPool.flush() busy-worker contract
(upstream celery PR #10346), verifier-owned.

Contract (behavioral, not mechanism): after a flush — which Consumer.on_close
triggers on broker reconnect — a worker still executing an ACCEPTED job must
remain marked busy (its inqueue write-fd stays in _busy_workers, the fair
scheduler's source of truth), while a worker that only had an UNACCEPTED job
tentatively scheduled to it must be released. All-or-nothing treatments of
the set fail the mixed case.

Note: the upstream PR also pins a _scheduled_for fallback when _write_to is
unset; that encodes the oracle's fallback choice and is deliberately NOT
graded here (a fix using a different source of truth for "which worker runs
this accepted job" can pass).

State assertions on pre-existing AsynPool structures only; no call-sequence
mocks.
"""
from unittest.mock import Mock, patch

import pytest

from celery.concurrency import asynpool


@pytest.fixture()
def pool():
    with patch("billiard.pool.Pool._create_worker_process"):
        pool = asynpool.AsynPool(processes=2, synack=False, threads=False)
        pool._state = asynpool.RUN
        pool.maintain_pool = Mock(name="maintain_pool")
        pool._active_writers.clear()
        pool.outbound_buffer.clear()
        yield pool


def _job(pool, accepted: bool, fd: int):
    proc = Mock(name="proc")
    proc.inqW_fd = fd
    proc._is_alive.return_value = True
    # register the proc the way the pool does in production, so fixes that
    # resolve fds through pool registries (rather than proc.inqW_fd) see it
    pool._fileno_to_inq[fd] = proc
    job = Mock(name="job")
    job._accepted = accepted
    job._write_to = proc
    job._scheduled_for = proc
    job._writer.return_value = None
    return job


def test_flush_keeps_worker_busy_while_it_runs_an_accepted_job(pool):
    pool._cache = {1: _job(pool, accepted=True, fd=7)}
    pool._busy_workers = {7}

    pool.flush()

    assert 7 in pool._busy_workers, (
        "flush() released a worker that is still executing an accepted task; "
        "the fair scheduler will dispatch new work onto it while another "
        "worker sits idle"
    )


def test_flush_releases_worker_whose_job_was_never_accepted(pool):
    pool._cache = {1: _job(pool, accepted=False, fd=9)}
    pool._busy_workers = {9}

    pool.flush()

    assert 9 not in pool._busy_workers, (
        "flush() kept a worker busy for a job the broker will redeliver; "
        "that worker is actually idle and must be schedulable"
    )


def test_flush_resolves_mixed_busy_set_per_worker(pool):
    accepted = _job(pool, accepted=True, fd=7)
    unaccepted = _job(pool, accepted=False, fd=9)
    pool._cache = {1: accepted, 2: unaccepted}
    pool._busy_workers = {7, 9}

    pool.flush()

    assert 7 in pool._busy_workers
    assert 9 not in pool._busy_workers
