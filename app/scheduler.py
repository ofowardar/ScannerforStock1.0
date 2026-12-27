
import logging

import pandas as pd

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.combining import OrTrigger

from app.candle_utils import calendar
from main import main


TIMEZONE = "Europe/Istanbul"

SCAN_TIMES = [
    (10, 15),
    (13, 0),
    (18, 30)
]

logger = logging.getLogger(__name__)


def is_trading_day(
    now: pd.Timestamp | None = None
) -> bool:
    """Check whether the current date is a BIST trading day."""

    if now is None:
        now = pd.Timestamp.now(tz=TIMEZONE)
    else:
        now = pd.Timestamp(now)

    if now.tzinfo is None:
        raise ValueError(
            "Current time must be timezone-aware."
        )

    local_now = now.tz_convert(TIMEZONE)

    session_date = pd.Timestamp(local_now.date())

    return bool(calendar.is_session(session_date))


def run_scan_job() -> None:
    """Execute a scheduled BIST scan."""

    try:
        if not is_trading_day():

            logger.info(
                "Scan skipped: Today is not a trading day."
            )

            return

        logger.info("Scheduled scan started.")

        main()

        logger.info("Scheduled scan finished.")

    except Exception:

        logger.exception("Scheduled scan failed.")


def create_scheduler() -> BlockingScheduler:
    """Create and configure the BIST scanner scheduler."""

    scheduler = BlockingScheduler(
        timezone=TIMEZONE
    )

    triggers = [
        CronTrigger(
            day_of_week="mon-fri",
            hour=hour,
            minute=minute,
            timezone=TIMEZONE
        )
        for hour, minute in SCAN_TIMES
    ]

    scheduler.add_job(
        func=run_scan_job,
        trigger=OrTrigger(triggers),
        id="bist_scan",
        name="BIST Daily and Weekly Scanner",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=900,
        replace_existing=True
    )

    return scheduler
