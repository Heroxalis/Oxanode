from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .runner import ProcessRunner


LogStream = Literal["stdout", "stderr"]


@dataclass(frozen=True, slots=True)
class LogReadResult:
    application_id: str
    stream: LogStream
    content: str
    lines: int
    size_bytes: int
    offset: int
    next_offset: int
    truncated: bool


class ApplicationLogManager:
    MAX_READ_BYTES = 1024 * 1024

    def __init__(
        self,
        runner: ProcessRunner,
        log_directory: Path,
    ) -> None:
        self.runner = runner
        self.log_directory = Path(log_directory).expanduser()

        if self.log_directory.is_symlink():
            raise ValueError("Log directory cannot be a symbolic link.")

        self.log_directory.mkdir(parents=True, exist_ok=True)
        self.log_directory = self.log_directory.resolve(strict=True)

    def read(
        self,
        application_id: str,
        stream: LogStream = "stdout",
        lines: int = 100,
    ) -> LogReadResult:
        """Read the latest N lines from an application's log."""

        if stream not in ("stdout", "stderr"):
            raise ValueError("Stream must be stdout or stderr.")

        if lines <= 0:
            raise ValueError("Line count must be greater than zero.")

        record = self._get_record(application_id)
        path = self._get_log_path(record, stream)

        if not path.exists():
            return LogReadResult(
                application_id=application_id,
                stream=stream,
                content="",
                lines=0,
                size_bytes=0,
                offset=0,
                next_offset=0,
                truncated=False,
            )

        size = path.stat().st_size
        start = max(0, size - self.MAX_READ_BYTES)

        with path.open("rb") as file:
            file.seek(start)
            content = file.read(self.MAX_READ_BYTES)

        truncated = start > 0

        if truncated:
            newline = content.find(b"\n")

            if newline != -1:
                content = content[newline + 1:]

        decoded = content.decode("utf-8", errors="replace")
        log_lines = decoded.splitlines()

        if len(log_lines) > lines:
            log_lines = log_lines[-lines:]

        result_content = "\n".join(log_lines)

        return LogReadResult(
            application_id=application_id,
            stream=stream,
            content=result_content,
            lines=len(log_lines),
            size_bytes=size,
            offset=start,
            next_offset=size,
            truncated=truncated,
        )

    def read_from(
        self,
        application_id: str,
        offset: int = 0,
        stream: LogStream = "stdout",
        max_bytes: int = 65536,
    ) -> LogReadResult:
        """Read log content starting at a byte offset."""

        if stream not in ("stdout", "stderr"):
            raise ValueError("Stream must be stdout or stderr.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        if max_bytes <= 0 or max_bytes > self.MAX_READ_BYTES:
            raise ValueError(
                f"max_bytes must be between 1 and {self.MAX_READ_BYTES}."
            )

        record = self._get_record(application_id)
        path = self._get_log_path(record, stream)

        if not path.exists():
            return LogReadResult(
                application_id=application_id,
                stream=stream,
                content="",
                lines=0,
                size_bytes=0,
                offset=0,
                next_offset=0,
                truncated=False,
            )

        size = path.stat().st_size

        if offset > size:
            raise ValueError("Offset exceeds the current log size.")

        with path.open("rb") as file:
            file.seek(offset)
            content = file.read(max_bytes)

        decoded = content.decode("utf-8", errors="replace")

        return LogReadResult(
            application_id=application_id,
            stream=stream,
            content=decoded,
            lines=len(decoded.splitlines()),
            size_bytes=size,
            offset=offset,
            next_offset=offset + len(content),
            truncated=(offset + len(content)) < size,
        )

    def _get_record(self, application_id: str):
        record = self.runner.inspect(application_id)

        if record is None:
            raise KeyError(
                f"No managed application found: {application_id}"
            )

        return record

    def _get_log_path(self, record, stream: LogStream) -> Path:
        raw_path = (
            record.stdout_path
            if stream == "stdout"
            else record.stderr_path
        )

        if not raw_path:
            raise FileNotFoundError(
                f"No {stream} log path registered for "
                f"{record.application_id}."
            )

        path = Path(raw_path)

        if path.is_symlink():
            raise ValueError("Log files cannot be symbolic links.")

        resolved = path.resolve(strict=False)

        try:
            resolved.relative_to(self.log_directory)
        except ValueError as exc:
            raise ValueError(
                "Log file is outside the configured log directory."
            ) from exc

        # Reject symlinked parent directories as well.
        current = path.parent

        while current != current.parent:
            if current.is_symlink():
                raise ValueError(
                    "Log directory components cannot be symbolic links."
                )

            if current == self.log_directory:
                break

            current = current.parent

        if not resolved.is_relative_to(self.log_directory):
            raise ValueError("Invalid log file location.")

        return resolved