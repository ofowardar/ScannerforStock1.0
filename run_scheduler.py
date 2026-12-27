
import logging

from app.scheduler import create_scheduler, SCAN_TIMES


def main():

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(name)s | "
            "%(message)s"
        )
    )

    logger = logging.getLogger(__name__)

    scheduler = create_scheduler()

    scan_times = ", ".join(
        f"{hour:02d}:{minute:02d}"
        for hour, minute in SCAN_TIMES
    )

    logger.info("BIST Scanner Scheduler started.")
    logger.info("Timezone: Europe/Istanbul")
    logger.info("Scheduled scan times: %s", scan_times)
    logger.info("Press Ctrl+C to stop the scheduler.")

    try:

        scheduler.start()

    except (KeyboardInterrupt, SystemExit):

        if scheduler.running:
            scheduler.shutdown(wait=True)

        logger.info("BIST Scanner Scheduler stopped.")


if __name__ == "__main__":
    main()
