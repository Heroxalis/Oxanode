
import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any

from oxanode_runner.metrics.collector import MetricsCollector

logger = logging.getLogger(__name__)


class MetricsService:
    def __init__(self, interval: float = 2.0, stale_after: float = 10.0):
        self.interval = interval
        self.stale_after = stale_after
        self.collector = MetricsCollector()

        self.latest_snapshot: dict[str, Any] | None = None
        self.last_successful_collection: str | None = None
        self.last_successful_collection_time: float | None = None
        self.last_error: str | None = None
        self.consecutive_failures = 0

        self._task: asyncio.Task | None = None

    async def start(self):
        if self._task is None or self._task.done():
            logger.info(
                "Starting metrics collection service with %.2f-second interval",
                self.interval,
            )
            self._task = asyncio.create_task(self._collection_loop())

    async def stop(self):
        if self._task is None:
            return

        logger.info("Stopping metrics collection service")

        self._task.cancel()

        try:
            await self._task
        except asyncio.CancelledError:
            pass

        self._task = None

    async def _collection_loop(self):
        while True:
            try:
                snapshot = await asyncio.to_thread(self.collector.collect)

                self.latest_snapshot = snapshot
                self.last_successful_collection = datetime.now(
                    timezone.utc
                ).isoformat()
                self.last_successful_collection_time = time.monotonic()
                self.last_error = None
                self.consecutive_failures = 0

            except asyncio.CancelledError:
                raise

            except Exception as error:
                self.last_error = str(error)
                self.consecutive_failures += 1

                logger.exception(
                    "Metrics collection failed (%s consecutive failures)",
                    self.consecutive_failures,
                )

            await asyncio.sleep(self.interval)

    def get_latest_snapshot(self):
        return self.latest_snapshot

    def get_status(self):
        age = None

        if self.last_successful_collection_time is not None:
            age = max(
                0.0,
                time.monotonic() - self.last_successful_collection_time,
            )

        running = self._task is not None and not self._task.done()
        stale = age is None or age > self.stale_after

        return {
            "running": running,
            "healthy": running and not stale,
            "stale": stale,
            "last_successful_collection": self.last_successful_collection,
            "snapshot_age_seconds": age,
            "consecutive_failures": self.consecutive_failures,
            "last_error": self.last_error,
        }