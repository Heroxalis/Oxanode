from __future__ import annotations

import os
import signal
import subprocess
import threading
import psutil

from datetime import datetime, timezone
from pathlib import Path

from ..applications.enums import ApplicationStatus
from .base import ProcessAdapter
from .models import ProcessLaunchSpec, ProcessRecord

class _AttachedProcess:
    """Popen-compatible handle for a process recovered through psutil."""

    def __init__(self, process: psutil.Process) -> None:
        self._process = process
        self.pid = process.pid
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is not None:
            return self.returncode

        try:
            if self._process.is_running():
                return None
        except psutil.Error:
            pass

        # For a process that was not our child, its original exit
        # code may not be available to this Python process.
        self.returncode = 0
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        if self.returncode is not None:
            return self.returncode

        try:
            result = self._process.wait(timeout=timeout)
        except psutil.TimeoutExpired:
            raise subprocess.TimeoutExpired(
                cmd=f"recovered-process:{self.pid}",
                timeout=timeout,
            )

        self.returncode = result if result is not None else 0
        return self.returncode

    def terminate(self) -> None:
        self._process.terminate()

    def kill(self) -> None:
        self._process.kill()


class ProcessRunner(ProcessAdapter):
    def __init__(self) -> None:
        self._processes: dict[str, subprocess.Popen] = {}
        self._records: dict[str, ProcessRecord] = {}
        self._log_handles: dict[str, tuple] = {}
        self._lock = threading.RLock()
        self._stop_requested: set[str] = set()
        
    def application_ids(self) -> tuple[str, ...]:
        """Return IDs of all processes managed by this runner."""
        with self._lock:
            return tuple(self._processes.keys())

    def start(self, spec: ProcessLaunchSpec) -> ProcessRecord:
        with self._lock:
            if not spec.application_id:
                raise ValueError("Application ID cannot be empty.")

            existing = self._processes.get(spec.application_id)

            if existing is not None and existing.poll() is None:
                raise RuntimeError(
                    f"Application {spec.application_id} is already running."
                )

            if not spec.command:
                raise ValueError("Process command cannot be empty.")

            working_directory = Path(
                spec.working_directory
            ).expanduser()

            if working_directory.is_symlink():
                raise ValueError(
                    "Working directory cannot be a symbolic link."
                )

            if not working_directory.is_dir():
                raise FileNotFoundError(
                    f"Working directory does not exist: {working_directory}"
                )

            working_directory = working_directory.resolve(strict=True)

            stdout_path = Path(spec.stdout_path).expanduser()
            stderr_path = Path(spec.stderr_path).expanduser()

            if stdout_path.is_symlink() or stderr_path.is_symlink():
                raise ValueError("Log files cannot be symbolic links.")

            if stdout_path.resolve() == stderr_path.resolve():
                raise ValueError(
                    "stdout and stderr must use separate log files."
                )

            stdout_path.parent.mkdir(parents=True, exist_ok=True)
            stderr_path.parent.mkdir(parents=True, exist_ok=True)

            environment = os.environ.copy()

            if spec.environment:
                for key, value in spec.environment.items():
                    if not isinstance(key, str) or not isinstance(value, str):
                        raise ValueError(
                            "Environment keys and values must be strings."
                        )

                    if not key or "=" in key or "\x00" in key or "\x00" in value:
                        raise ValueError(
                            "Invalid environment variable."
                        )

                    environment[key] = value

            stdout_handle = None
            stderr_handle = None
            started_at = datetime.now(timezone.utc)

            try:
                stdout_handle = stdout_path.open("ab")
                stderr_handle = stderr_path.open("ab")

                popen_options = {
                    "args": list(spec.command),
                    "cwd": working_directory,
                    "env": environment,
                    "stdin": subprocess.DEVNULL,
                    "stdout": stdout_handle,
                    "stderr": stderr_handle,
                    "shell": False,
                    "close_fds": True,
                }

                if os.name == "nt":
                    popen_options["creationflags"] = (
                        subprocess.CREATE_NEW_PROCESS_GROUP
                    )
                else:
                    popen_options["start_new_session"] = True

                process = subprocess.Popen(**popen_options)
                process_info = psutil.Process(process.pid)

                try:
                    process_created_at = process_info.create_time()
                except psutil.Error as exc:
                    process.terminate()
                    process.wait(timeout=5)
                    raise RuntimeError(
                        "Unable to capture process creation time."
                    ) from exc

                try:
                    process_executable = process_info.exe()
                except psutil.Error:
                    process_executable = None

            except (OSError, ValueError) as exc:
                if stdout_handle:
                    stdout_handle.close()

                if stderr_handle:
                    stderr_handle.close()

                record = ProcessRecord(
                    application_id=spec.application_id,
                    runtime=spec.runtime,
                    pid=0,
                    status=ApplicationStatus.FAILED,
                    command=spec.command,
                    working_directory=str(working_directory),
                    started_at=started_at,
                    stdout_path=str(stdout_path),
                    stderr_path=str(stderr_path),
                    error_message=str(exc),
                )

                self._records[spec.application_id] = record
                return record

            self._stop_requested.discard(spec.application_id)
            self._processes[spec.application_id] = process
            self._log_handles[spec.application_id] = (
                stdout_handle,
                stderr_handle,
            )

            record = ProcessRecord(
                application_id=spec.application_id,
                runtime=spec.runtime,
                pid=process.pid,
                status=ApplicationStatus.RUNNING,
                command=spec.command,
                working_directory=str(working_directory),
                started_at=started_at,
                stdout_path=str(stdout_path),
                stderr_path=str(stderr_path),
                process_created_at=process_created_at,
                process_executable=process_executable
            )

            self._records[spec.application_id] = record

            # Catch applications that exit immediately after launch.
            return self._refresh_record(spec.application_id)
        
    
    def attach(self, record: ProcessRecord) -> ProcessRecord:
        """
        Reattach to a process only after verifying its persisted identity.

        This does not launch a new process.
        """
        with self._lock:
            application_id = record.application_id

            if not application_id:
                raise ValueError("Application ID cannot be empty.")

            if record.pid <= 0:
                raise ValueError("PID must be positive.")

            if record.process_created_at is None:
                raise ValueError(
                    "Process creation time is required for recovery."
                )

            if not record.working_directory:
                raise ValueError(
                    "Working directory is required for recovery."
                )

            existing = self._processes.get(application_id)

            if existing is not None and existing.poll() is None:
                raise RuntimeError(
                    f"Application {application_id} is already managed."
                )

            try:
                process_info = psutil.Process(record.pid)

                if not process_info.is_running():
                    raise RuntimeError("Process is no longer running.")

                actual_created_at = process_info.create_time()

                if abs(
                    actual_created_at - record.process_created_at
                ) > 0.01:
                    raise RuntimeError(
                        "PID identity mismatch: creation time differs."
                    )

                actual_executable = process_info.exe()
                actual_working_directory = process_info.cwd()

            except psutil.NoSuchProcess as exc:
                raise RuntimeError(
                    f"Process {record.pid} no longer exists."
                ) from exc

            except psutil.AccessDenied as exc:
                raise RuntimeError(
                    "Insufficient permissions to verify process identity."
                ) from exc

            if (
                record.process_executable is not None
                and actual_executable != record.process_executable
            ):
                raise RuntimeError(
                    "Process identity mismatch: executable differs."
                )

            expected_cwd = str(
                Path(record.working_directory).resolve()
            )
            actual_cwd = str(Path(actual_working_directory).resolve())

            if actual_cwd != expected_cwd:
                raise RuntimeError(
                    "Process identity mismatch: working directory differs."
                )

            if os.name != "nt":
                try:
                    process_group = os.getpgid(record.pid)
                except ProcessLookupError as exc:
                    raise RuntimeError(
                        "Process disappeared during recovery."
                    ) from exc

                if process_group != record.pid:
                    raise RuntimeError(
                        "Process is not the expected session leader."
                    )

            attached = _AttachedProcess(process_info)

            self._processes[application_id] = attached
            self._records[application_id] = record
            self._stop_requested.discard(application_id)

            return record


    def stop(
        self,
        application_id: str,
        timeout: float = 10.0,
    ) -> ProcessRecord:
        if timeout < 0:
            raise ValueError("Stop timeout cannot be negative.")

        with self._lock:
            process = self._processes.get(application_id)

            if process is None:
                raise KeyError(
                    f"No managed process found for {application_id}."
                )

            if process.poll() is not None:
                return self._refresh_record(application_id)

            self._stop_requested.add(application_id)
            record = self._records[application_id]

            self._records[application_id] = ProcessRecord(
                application_id=record.application_id,
                runtime=record.runtime,
                pid=record.pid,
                status=ApplicationStatus.STOPPING,
                command=record.command,
                working_directory=record.working_directory,
                started_at=record.started_at,
                stdout_path=record.stdout_path,
                stderr_path=record.stderr_path,
            )

            try:
                if os.name == "nt":
                    process.terminate()
                else:
                    os.killpg(process.pid, signal.SIGTERM)

            except ProcessLookupError:
                pass

            except OSError:
                if process.poll() is None:
                    process.terminate()

        try:
            process.wait(timeout=timeout)

        except subprocess.TimeoutExpired:
            with self._lock:
                if process.poll() is None:
                    try:
                        if os.name == "nt":
                            process.kill()
                        else:
                            os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

            process.wait()

        with self._lock:
            return self._refresh_record(application_id)

    def inspect(self, application_id: str) -> ProcessRecord | None:
        with self._lock:
            if application_id not in self._records:
                return None

            return self._refresh_record(application_id)

    def is_running(self, application_id: str) -> bool:
        with self._lock:
            process = self._processes.get(application_id)

            if process is None:
                return False

            return process.poll() is None

    def _refresh_record(self, application_id: str) -> ProcessRecord:
        process = self._processes.get(application_id)
        record = self._records[application_id]

        if process is None or process.poll() is None:
            return record

        exit_code = process.returncode
        intentional_stop = application_id in self._stop_requested

        status = (
            ApplicationStatus.STOPPED
            if intentional_stop
            else ApplicationStatus.CRASHED
        )

        self._stop_requested.discard(application_id)

        self._close_logs(application_id)

        updated = ProcessRecord(
            application_id=record.application_id,
            runtime=record.runtime,
            pid=record.pid,
            status=status,
            command=record.command,
            working_directory=record.working_directory,
            started_at=record.started_at,
            stopped_at=datetime.now(timezone.utc),
            exit_code=exit_code,
            stdout_path=record.stdout_path,
            stderr_path=record.stderr_path,
            process_created_at=record.process_created_at,
            process_executable=record.process_executable,
        )

        self._records[application_id] = updated
        return updated

    def _close_logs(self, application_id: str) -> None:
        handles = self._log_handles.pop(application_id, None)

        if handles is None:
            return

        for handle in handles:
            if not handle.closed:
                handle.close()
