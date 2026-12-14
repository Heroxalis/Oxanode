from __future__ import annotations

import threading

from collections.abc import Callable

from ..applications.enums import ApplicationStatus
from .models import ProcessRecord
from .runner import ProcessRunner


class ProcessMonitor:
    def __init__(
        self,
        runner: ProcessRunner,
        interval: float = 2.0,
        on_exit: Callable[[ProcessRecord], None] | None = None,
    ) -> None:
        if interval <= 0:
            raise ValueError(
                "Monitoring interval must be greater than zero."
            )

        self.runner = runner
        self.interval = interval
        self.on_exit = on_exit

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()

        self._records: dict[str, ProcessRecord] = {}
        self._reported_exits: set[tuple[str, int]] = set()

    @property
    def running(self) -> bool:
        with self._lock:
            return (
                self._thread is not None
                and self._thread.is_alive()
            )

    def start(self) -> None:
        with self._lock:
            if self.running:
                return

            self._stop_event.clear()

            self._thread = threading.Thread(
                target=self._monitor_loop,
                name="oxanode-process-monitor",
                daemon=True,
            )

            self._thread.start()

    def stop(self, timeout: float | None = 5.0) -> None:
        if timeout is not None and timeout < 0:
            raise ValueError(
                "Monitor stop timeout cannot be negative."
            )

        with self._lock:
            thread = self._thread

            if thread is None:
                return

            self._stop_event.set()

        if thread is not threading.current_thread():
            thread.join(timeout=timeout)

        with self._lock:
            if not thread.is_alive():
                self._thread = None

    def check_once(self) -> tuple[ProcessRecord, ...]:
        """Perform one monitoring cycle."""
        updated_records: list[ProcessRecord] = []

        for application_id in self.runner.application_ids():
            try:
                record = self.runner.inspect(application_id)

                if record is None:
                    continue

                with self._lock:
                    self._records[application_id] = record

                updated_records.append(record)

                if record.status in {
                    ApplicationStatus.STOPPED,
                    ApplicationStatus.CRASHED,
                    ApplicationStatus.FAILED,
                }:
                    self._notify_exit(record)

            except Exception:
                # One failed inspection must not stop other checks.
                continue

        return tuple(updated_records)

    def get_record(
        self,
        application_id: str,
    ) -> ProcessRecord | None:
        with self._lock:
            return self._records.get(application_id)

    def get_records(self) -> tuple[ProcessRecord, ...]:
        with self._lock:
            return tuple(self._records.values())

    def _monitor_loop(self) -> None:
        while not self._stop_event.is_set():
            self.check_once()
            self._stop_event.wait(self.interval)

    def _notify_exit(self, record: ProcessRecord) -> None:
        process_identity = (
            record.application_id,
            record.pid,
        )

        with self._lock:
            if process_identity in self._reported_exits:
                return

            self._reported_exits.add(process_identity)

        if self.on_exit is not None:
            try:
                self.on_exit(record)
            except Exception:
                # Callback errors must not terminate monitoring.
                pass
