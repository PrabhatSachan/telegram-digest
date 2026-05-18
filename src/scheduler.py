# APScheduler setup — daily digest trigger at operator-configured time.

import logging
from datetime import datetime, timezone, date

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


def build_scheduler(digest_callback, hour: int, minute: int) -> AsyncIOScheduler:
    """
    Create and return an AsyncIOScheduler that fires digest_callback daily
    at the given UTC hour:minute.

    digest_callback must be an async callable that accepts no arguments.
    """
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        digest_callback,
        trigger=CronTrigger(hour=hour, minute=minute),
        id="daily_digest",
        replace_existing=True,
        name="Daily Telegram digest",
    )
    return scheduler


def today_label() -> str:
    """Return today's date formatted for the digest header (e.g. '16 May 2026')."""
    now = datetime.now(timezone.utc)
    # str(day) strips leading zero — %-d is Linux-only, not safe on Windows
    return f"{now.day} {now.strftime('%B %Y')}"
