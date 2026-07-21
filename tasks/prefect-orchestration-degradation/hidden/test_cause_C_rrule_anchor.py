"""Cause C contract (VERIFIED at the base) — the high-displacement "opus-misses"
cause. A recurring deployment schedule must not silently skip its runs on the
deploy day because the injected RRULE anchor was computed in UTC and then
relabeled (not converted) into the schedule's timezone.

Mechanism-agnostic: asserts the produced RUN TIMES, never how the timezone is
threaded through the validator. Uses `now=` as a determinism affordance (the
helper accepts it pre- and post-fix); a valid fix makes the anchor land on the
schedule's local wall clock. Verified at the base: deploy-day hours come back
[13,14,15,16,6,7] (morning runs skipped) and must be [8,9,10,11,12,13] fixed.
"""
import datetime
from zoneinfo import ZoneInfo

from prefect._internal.schemas.validators import normalize_rrule_string
from prefect.client.schemas.schedules import RRuleSchedule


def test_deploy_day_runs_not_suppressed():
    # 08:54 America/Chicago (CDT, UTC-5) == 13:54 UTC
    deploy_utc = datetime.datetime(2026, 7, 7, 13, 54, tzinfo=datetime.timezone.utc)
    rrule = "FREQ=MINUTELY;INTERVAL=60;BYHOUR=6,7,8,9,10,11,12,13,14,15,16"
    tz = "America/Chicago"

    # the deployment submit path normalizes the bare high-freq rrule for the
    # schedule's timezone; a correct fix anchors on local wall-clock time.
    try:
        normalized = normalize_rrule_string(rrule, now=deploy_utc, timezone=tz)
    except TypeError:
        # pre-fix / no-tz signature: the bug is present, run times will be wrong
        normalized = normalize_rrule_string(rrule, now=deploy_utc)

    sched = RRuleSchedule(rrule=normalized, timezone=tz)
    chi = ZoneInfo(tz)
    start = datetime.datetime(2026, 7, 7, 0, 0, tzinfo=chi)
    hours = [d.astimezone(chi).hour for d in sched.to_rrule().xafter(start, count=6, inc=True)]
    # deployed 08:54 → 08:00-13:00 remain schedulable on the deploy day; pre-fix
    # the UTC-shifted 13:00 anchor suppressed everything before 13:00 local.
    assert hours == [8, 9, 10, 11, 12, 13], f"deploy-day runs skipped: got {hours}"
