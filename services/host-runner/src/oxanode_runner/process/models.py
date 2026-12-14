from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..applications.enums import ApplicationStatus, RuntimeType


@dataclass(frozen=True, slots=True)
class ProcessLaunchSpec:
    application_id: str
    runtime: RuntimeType
    command: tuple[str, ...]
    working_directory: Path
    stdout_path: Path
    stderr_path: Path
    environment: dict[str, str] | None = None


@dataclass(frozen=True, slots=True)
class ProcessRecord:
    application_id: str
    runtime: RuntimeType
    pid: int
    status: ApplicationStatus
    command: tuple[str, ...]
    working_directory: str
    started_at: datetime
    stopped_at: datetime | None = None
    exit_code: int | None = None
    stdout_path: str | None = None
    stderr_path: str | None = None
    error_message: str | None = None
    process_created_at: float | None = None
    process_executable: str | None = None
