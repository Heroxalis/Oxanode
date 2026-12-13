from __future__ import annotations

import os
import subprocess
import time

from pathlib import Path

from ..applications.enums import RuntimeType
from .installer import DependencyInstaller, InstallationResult


class PythonDependencyInstaller(DependencyInstaller):
    runtime_type = RuntimeType.PYTHON

    def install(
        self,
        application_path: Path,
        environment_path: Path | None,
        timeout: float = 600.0,
    ) -> InstallationResult:

        started_at = time.monotonic()

        command: tuple[str, ...] = ()
        stdout = ""
        stderr = ""

        def result(
            success: bool,
            exit_code: int | None = None,
            timed_out: bool = False,
            error_message: str | None = None,
            dependency_path: str | None = None,
        ) -> InstallationResult:
            return InstallationResult(
                runtime=self.runtime_type,
                success=success,
                command=command,
                exit_code=exit_code,
                stdout=stdout,
                stderr=stderr,
                duration_seconds=time.monotonic() - started_at,
                timed_out=timed_out,
                error_message=error_message,
                dependency_path=dependency_path,
            )

        # Validate timeout.
        if timeout <= 0:
            return result(
                success=False,
                error_message="Installation timeout must be greater than zero.",
            )

        # Validate application directory before resolving it.
        application_path = Path(application_path).expanduser()

        if application_path.is_symlink():
            return result(
                success=False,
                error_message="Application directory cannot be a symbolic link.",
            )

        if not application_path.is_dir():
            return result(
                success=False,
                error_message=f"Application directory does not exist: {application_path}",
            )

        application_path = application_path.resolve(strict=True)

        # Validate environment directory.
        if environment_path is None:
            return result(
                success=False,
                error_message="Python environment path is required.",
            )

        environment_path = Path(environment_path).expanduser()

        if environment_path.is_symlink():
            return result(
                success=False,
                error_message="Python environment cannot be a symbolic link.",
            )

        if not environment_path.is_dir():
            return result(
                success=False,
                error_message=f"Python environment does not exist: {environment_path}",
            )

        environment_path = environment_path.resolve(strict=True)

        # Locate the environment's Python interpreter.
        python_executable = (
            environment_path / "Scripts" / "python.exe"
            if os.name == "nt"
            else environment_path / "bin" / "python"
        )

        if not python_executable.is_file():
            return result(
                success=False,
                error_message="Python interpreter was not found in the application environment.",
            )

        # Validate requirements.txt.
        requirements_file = application_path / "requirements.txt"

        if requirements_file.is_symlink():
            return result(
                success=False,
                error_message="requirements.txt cannot be a symbolic link.",
            )

        if not requirements_file.is_file():
            return result(
                success=False,
                error_message="Python application requires a regular requirements.txt file.",
            )

        # Determine the environment's site-packages directory.
        if os.name == "nt":
            dependency_path = (
                environment_path / "Lib" / "site-packages"
            )
        else:
            matches = sorted(
                (environment_path / "lib").glob(
                    "python*/site-packages"
                )
            )

            if not matches:
                return result(
                    success=False,
                    error_message="Python environment has no site-packages directory.",
                )

            dependency_path = matches[0]

        if not dependency_path.is_dir():
            return result(
                success=False,
                error_message="Python site-packages directory does not exist.",
            )

        # Install dependencies using the application's interpreter.
        command = (
            str(python_executable),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-input",
            "-r",
            str(requirements_file),
        )

        process_environment = os.environ.copy()
        process_environment["PIP_NO_INPUT"] = "1"
        process_environment["PYTHONUNBUFFERED"] = "1"

        try:
            completed = subprocess.run(
                command,
                cwd=application_path,
                env=process_environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
                shell=False,
            )

            stdout = completed.stdout
            stderr = completed.stderr

            if completed.returncode != 0:
                return result(
                    success=False,
                    exit_code=completed.returncode,
                    error_message="Python dependency installation failed.",
                    dependency_path=str(dependency_path),
                )

            return result(
                success=True,
                exit_code=0,
                dependency_path=str(dependency_path),
            )

        except subprocess.TimeoutExpired as exc:
            stdout = (
                exc.stdout.decode("utf-8", errors="replace")
                if isinstance(exc.stdout, bytes)
                else exc.stdout or ""
            )
            stderr = (
                exc.stderr.decode("utf-8", errors="replace")
                if isinstance(exc.stderr, bytes)
                else exc.stderr or ""
            )

            return result(
                success=False,
                timed_out=True,
                error_message=f"Python dependency installation exceeded {timeout} seconds.",
                dependency_path=str(dependency_path),
            )

        except OSError as exc:
            return result(
                success=False,
                error_message=f"Could not execute Python dependency installer: {exc}",
                dependency_path=str(dependency_path),
            )