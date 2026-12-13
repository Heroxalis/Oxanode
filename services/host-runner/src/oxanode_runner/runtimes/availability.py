
from __future__ import annotations

import re
import shutil
import subprocess

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence

from ..applications.enums import RuntimeType

@dataclass(frozen=True, slots=True)
class RuntimeInstallation:
    name: str
    available: bool
    executable: str | None = None
    version: str | None = None
    version_tuple: tuple[int, ...] | None = None
    error: str | None = None

@dataclass(frozen=True, slots=True)
class RuntimeAvailabilityReport:
    checked_at: datetime
    nodejs: RuntimeInstallation
    npm: RuntimeInstallation
    python: RuntimeInstallation
    pip: RuntimeInstallation

    @property
    def nodejs_ready(self) -> bool:
        return self.nodejs.available and self.npm.available

    @property
    def python_ready(self) -> bool:
        return self.python.available and self.pip.available

    def is_ready(self, runtime: RuntimeType) -> bool:
        if runtime == RuntimeType.NODEJS:
            return self.nodejs_ready

        if runtime == RuntimeType.PYTHON:
            return self.python_ready

        return False

class RuntimeAvailabilityChecker:
    """
    Checks which supported runtimes and package managers
    are installed on the host.

    Commands are executed without a shell and with a timeout.
    This class does not install or modify anything.
    """

    TIMEOUT_SECONDS = 5

    VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")

    def check(self) -> RuntimeAvailabilityReport:
        nodejs = self._check_command(
            name="Node.js",
            executable_name="node",
            arguments=("--version",),
        )

        npm = self._check_command(
            name="npm",
            executable_name="npm",
            arguments=("--version",),
        )

        python = self._check_python()

        pip = self._check_pip(python)

        return RuntimeAvailabilityReport(
            checked_at=datetime.now(timezone.utc),
            nodejs=nodejs,
            npm=npm,
            python=python,
            pip=pip,
        )

    def _check_python(self) -> RuntimeInstallation:
        """
        Find a usable Python interpreter.

        Prefer python3 on Unix-like systems and python on Windows,
        while retaining a fallback to the other executable name.
        """

        import os

        candidates = (
            ("python", "python3")
            if os.name == "nt"
            else ("python3", "python")
        )

        errors: list[str] = []

        for executable_name in candidates:
            result = self._check_command(
                name="Python",
                executable_name=executable_name,
                arguments=("--version",),
            )

            if result.available:
                return result

            if result.error:
                errors.append(result.error)

        return RuntimeInstallation(
            name="Python",
            available=False,
            error="; ".join(errors) or "Python was not found in PATH.",
        )

    def _check_pip(
        self,
        python: RuntimeInstallation,
    ) -> RuntimeInstallation:
        """
        Check pip using the selected Python interpreter.
        """

        if not python.available or not python.executable:
            return RuntimeInstallation(
                name="pip",
                available=False,
                error="Cannot check pip because Python is unavailable.",
            )

        return self._check_command(
            name="pip",
            executable_name=python.executable,
            arguments=("-m", "pip", "--version"),
        )

    def _check_command(
        self,
        name: str,
        executable_name: str,
        arguments: Sequence[str],
    ) -> RuntimeInstallation:
        executable = shutil.which(executable_name)

        if executable is None:
            return RuntimeInstallation(
                name=name,
                available=False,
                error=f"{executable_name} was not found in PATH.",
            )

        try:
            completed = subprocess.run(
                [executable, *arguments],
                capture_output=True,
                text=True,
                timeout=self.TIMEOUT_SECONDS,
                check=False,
            )

        except subprocess.TimeoutExpired:
            return RuntimeInstallation(
                name=name,
                available=False,
                executable=executable,
                error=f"{name} version check timed out.",
            )

        except OSError as exc:
            return RuntimeInstallation(
                name=name,
                available=False,
                executable=executable,
                error=f"Unable to execute {name}: {exc}",
            )

        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip()

            return RuntimeInstallation(
                name=name,
                available=False,
                executable=executable,
                error=detail or f"{name} returned a non-zero exit code.",
            )

        output = (
            completed.stdout.strip()
            or completed.stderr.strip()
        )

        if not output:
            return RuntimeInstallation(
                name=name,
                available=False,
                executable=executable,
                error=f"{name} did not return version information.",
            )

        version_match = self.VERSION_PATTERN.search(output)

        if version_match is None:
            return RuntimeInstallation(
                name=name,
                available=False,
                executable=executable,
                error=f"Unable to parse {name} version: {output}",
            )

        version_tuple = tuple(
            int(part)
            for part in version_match.groups()
            if part is not None
        )

        version = ".".join(
            str(part) for part in version_tuple
        )

        return RuntimeInstallation(
            name=name,
            available=True,
            executable=executable,
            version=version,
            version_tuple=version_tuple,
        )