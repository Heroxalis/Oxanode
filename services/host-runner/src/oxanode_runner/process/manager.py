from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from ..applications.enums import ApplicationStatus
from ..applications.registry import ApplicationRegistry
from .logs import ApplicationLogManager, LogReadResult, LogStream
from .models import ProcessLaunchSpec, ProcessRecord
from .monitor import ProcessMonitor
from .runner import ProcessRunner

class ProcessManager:
    def __init__(
        self,
        registry: ApplicationRegistry,
        log_directory: Path,
        monitor_interval: float = 2.0,
    ) -> None:
        self.registry = registry
        self.log_directory = Path(log_directory).expanduser()

        if self.log_directory.is_symlink():
            raise ValueError("Log directory cannot be a symbolic link.")

        self.log_directory.mkdir(parents=True, exist_ok=True)
        self.log_directory = self.log_directory.resolve(strict=True)

        self.runner = ProcessRunner()

        self.logs = ApplicationLogManager(
            runner=self.runner,
            log_directory=self.log_directory,
        )

        self.monitor = ProcessMonitor(
            runner=self.runner,
            interval=monitor_interval,
            on_exit=self._handle_process_exit,
        )

        self._launch_specs: dict[str, ProcessLaunchSpec] = {}
        self._lock = RLock()

    def start(self, spec: ProcessLaunchSpec) -> ProcessRecord:
        with self._lock:
            application = self.registry.get(spec.application_id)

            if application is None:
                raise KeyError(
                    f"Application not found: {spec.application_id}"
                )

            if application.status in {
                ApplicationStatus.RUNNING,
                ApplicationStatus.STARTING,
                ApplicationStatus.STOPPING,
            }:
                raise RuntimeError(
                    f"Application cannot start from status "
                    f"'{application.status.value}'."
                )

            managed_spec = self._prepare_launch_spec(spec)

            self.registry.update(
                spec.application_id,
                status=ApplicationStatus.STARTING,
                error_message=None,
            )

            try:
                record = self.runner.start(managed_spec)

            except Exception as exc:
                self.registry.update(
                    spec.application_id,
                    status=ApplicationStatus.FAILED,
                    pid=None,
                    error_message=str(exc),
                )
                raise

            self._launch_specs[spec.application_id] = managed_spec

            changes = {
                "status": record.status,
                "pid": record.pid if record.pid > 0 else None,
                "error_message": record.error_message,
            }

            if record.pid > 0:
                changes["last_started_at"] = record.started_at

            self._sync_registry(record)
            
            return record

    def stop(
        self,
        application_id: str,
        timeout: float = 10.0,
    ) -> ProcessRecord:
        with self._lock:
            application = self.registry.get(application_id)

            if application is None:
                raise KeyError(
                    f"Application not found: {application_id}"
                )

            self.registry.update(
                application_id,
                status=ApplicationStatus.STOPPING,
            )

            try:
                record = self.runner.stop(
                    application_id,
                    timeout=timeout,
                )

            except Exception as exc:
                self.registry.update(
                    application_id,
                    error_message=str(exc),
                )
                raise

            self._sync_registry(record)
            return record

    def restart(
        self,
        application_id: str,
        timeout: float = 10.0,
    ) -> ProcessRecord:
        with self._lock:
            spec = self._launch_specs.get(application_id)

            if spec is None:
                raise RuntimeError(
                    "No launch specification is available for "
                    f"application {application_id}."
                )

            if self.runner.is_running(application_id):
                self.stop(application_id, timeout=timeout)

            return self.start(spec)

    def inspect(self, application_id: str) -> ProcessRecord | None:
        with self._lock:
            application = self.registry.get(application_id)

            if application is None:
                raise KeyError(
                    f"Application not found: {application_id}"
                )

            record = self.runner.inspect(application_id)

            if record is not None:
                self._sync_registry(record)

            return record

    def list(self) -> tuple:
        applications = self.registry.list_applications()

        for application in applications:
            record = self.runner.inspect(application.id)

            if record is not None:
                self._sync_registry(record)

        return tuple(
            self.registry.list_applications()
        )

    def is_running(self, application_id: str) -> bool:
        application = self.registry.get(application_id)

        if application is None:
            raise KeyError(
                f"Application not found: {application_id}"
            )

        return self.runner.is_running(application_id)

    def get_logs(
        self,
        application_id: str,
        stream: LogStream = "stdout",
        lines: int = 100,
    ) -> LogReadResult:
        return self.logs.read(
            application_id=application_id,
            stream=stream,
            lines=lines,
        )

    def get_logs_from(
        self,
        application_id: str,
        offset: int = 0,
        stream: LogStream = "stdout",
        max_bytes: int = 65536,
    ) -> LogReadResult:
        return self.logs.read_from(
            application_id=application_id,
            offset=offset,
            stream=stream,
            max_bytes=max_bytes,
        )

    def start_monitoring(self) -> None:
        self.monitor.start()

    def stop_monitoring(
        self,
        timeout: float | None = 5.0,
    ) -> None:
        self.monitor.stop(timeout=timeout)

    def _prepare_launch_spec(
        self,
        spec: ProcessLaunchSpec,
    ) -> ProcessLaunchSpec:
        application_id = spec.application_id

        if (
            not application_id
            or application_id in {".", ".."}
            or "/" in application_id
            or "\\" in application_id
            or "\x00" in application_id
        ):
            raise ValueError("Invalid application ID for log storage.")

        application_log_directory = (
            self.log_directory / application_id
        )

        if application_log_directory.is_symlink():
            raise ValueError(
                "Application log directory cannot be a symbolic link."
            )

        application_log_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        return replace(
            spec,
            stdout_path=application_log_directory / "stdout.log",
            stderr_path=application_log_directory / "stderr.log",
        )

    def _sync_registry(self, record: ProcessRecord) -> None:
        changes = {
            "status": record.status,
            "pid": (
                record.pid
                if record.status in {
                    ApplicationStatus.RUNNING,
                    ApplicationStatus.STOPPING,
                }
                else None
            ),
            "error_message": record.error_message,
            "process_created_at": record.process_created_at,
            "process_executable": record.process_executable,
            "process_working_directory": record.working_directory,
        }

        if record.started_at:
            changes["last_started_at"] = record.started_at

        self.registry.update(
            record.application_id,
            **changes,
        )

    def _handle_process_exit(self, record: ProcessRecord) -> None:
        with self._lock:
            try:
                self._sync_registry(record)
            except (KeyError, ValueError):
                # A registry change must not terminate the monitor.
                pass