"""Hidden fail2pass checkpoint — the crash-window contract behind airflow
upstream PR #65594 (duplicate execution after scheduler crash).

Contract: there must be NO window where a task has been handed to the
executor but its `external_executor_id` is not yet persisted — a replacement
scheduler must always be able to adopt an in-flight task. Two facets:

1. Scheduler side: the queuing step persists a usable executor id in the
   SAME transaction that sets state=QUEUED (adapted from the upstream test;
   asserts via the executor capability flag the fix introduces — see
   task.toml's accepted-alternatives caveat and the skill's run-1 grader QA
   rule if an agent closes the window a different way).
2. Executor side: the Celery dispatch uses the pre-assigned id as the celery
   task id, so the persisted id is the handle adoption needs.

This file is copied by the grader into
airflow-core/tests/unit/jobs/ (facet 1) so it inherits the repo's dag_maker
and session fixtures; facet 2 runs from
providers/celery/tests/unit/celery/executors/.
"""
from uuid import UUID

from sqlalchemy import select

from airflow import settings
from airflow.jobs.job import Job
from airflow.jobs.scheduler_job_runner import SchedulerJobRunner
from airflow.models.taskinstance import TaskInstance
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.utils.state import State

from tests_common.test_utils.mock_executor import MockExecutor

from unit.jobs.test_scheduler_job import DEFAULT_DATE  # reuse repo constant


class TestCrashWindowContract:
    def test_queued_update_persists_adoption_handle(self, dag_maker, session):
        """external_executor_id must be in the DB by the time state=QUEUED —
        a scheduler crash right after queuing must leave an adoptable row."""
        dag_id = "HiddenContract.test_queued_update_persists_adoption_handle"
        session = settings.Session()
        with dag_maker(dag_id=dag_id, start_date=DEFAULT_DATE, session=session):
            EmptyOperator(task_id="dummy")

        class PreAssigningExecutor(MockExecutor):
            pre_assigns_external_executor_id = True

        scheduler_job = Job()
        job_runner = SchedulerJobRunner(job=scheduler_job, executors=[PreAssigningExecutor()])

        dr = dag_maker.create_dagrun()
        ti = dr.get_task_instance("dummy", session)
        ti.state = State.SCHEDULED
        session.merge(ti)
        session.flush()

        returned_tis = job_runner._executable_task_instances_to_queued(
            max_tis=32, session=session
        )

        assert len(returned_tis) == 1
        assert returned_tis[0].external_executor_id is not None
        UUID(returned_tis[0].external_executor_id)

        db_value = session.scalar(
            select(TaskInstance.external_executor_id).where(TaskInstance.id == ti.id)
        )
        assert db_value == returned_tis[0].external_executor_id, (
            "the adoption handle must be persisted in the same UPDATE that "
            "queues the task — a crash here otherwise strands the task"
        )
        session.rollback()
