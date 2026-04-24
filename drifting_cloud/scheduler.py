import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


def run_scheduled(pipeline_fn, interval_days: int) -> None:
    scheduler = BlockingScheduler(timezone="UTC")

    trigger = IntervalTrigger(days=interval_days)
    scheduler.add_job(pipeline_fn, trigger=trigger, next_run_time=datetime.now(timezone.utc))

    logger.info(
        "Scheduler started. Pipeline will run every %d day(s). Press Ctrl+C to stop.",
        interval_days,
    )

    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user.")
        scheduler.shutdown(wait=False)
