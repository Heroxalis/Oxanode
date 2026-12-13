from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

from pathlib import Path

from ..applications.enums import RuntimeType
from .installer import DependencyInstaller, InstallationResult


class NodeJSDependencyInstaller(DependencyInstaller):
    runtime_type = RuntimeType.NODEJS

    def __init__(self):
        self.npm_executable = shutil.which("npm")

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

        if timeout <= 0:
            return result(
                success=False,
                error_message="Installation timeout must be greater than zero.",
            )

        if not self.npm_executable:
            return result(
                success=False,
                error_message="npm is not installed or not in PATH.",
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

        # Validate package.json.
        package_file = application_path / "package.json"

        if package_file.is_symlink() or not package_file.is_file():
            return result(
                success=False,
                error_message="Node.js application requires a regular package.json.",
            )

        try:
            with package_file.open("r", encoding="utf-8") as file:
                package_data = json.load(file)

            if not isinstance(package_data, dict):
                raise ValueError("package.json must contain a JSON object.")

        except (OSError, json.JSONDecodeError, ValueError) as exc:
            return result(
                success=False,
                error_message=f"Invalid package.json: {exc}",
            )

        # Check for package-lock.json.
        lock_file = application_path / "package-lock.json"

        if lock_file.is_symlink():
            return result(
                success=False,
                error_message="package-lock.json cannot be a symbolic link.",
            )

        if lock_file.exists():
            if not lock_file.is_file():
                return result(
                    success=False,
                    error_message="package-lock.json must be a regular file.",
                )

            try:
                with lock_file.open("r", encoding="utf-8") as file:
                    lock_data = json.load(file)

                if not isinstance(lock_data, dict):
                    raise ValueError(
                        "package-lock.json must contain a JSON object."
                    )

            except (OSError, json.JSONDecodeError, ValueError) as exc:
                return result(
                    success=False,
                    error_message=f"Invalid package-lock.json: {exc}",
                )

            install_command = "ci"

        else:
            install_command = "install"

        # Validate local dependency directory.
        dependency_path = application_path / "node_modules"

        if dependency_path.is_symlink():
            return result(
                success=False,
                error_message="node_modules cannot be a symbolic link.",
            )

        if dependency_path.exists() and not dependency_path.is_dir():
            return result(
                success=False,
                error_message="node_modules exists but is not a directory.",
            )

        # Install dependencies locally.
        command = (
            self.npm_executable,
            install_command,
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "--no-progress",
        )

        process_environment = os.environ.copy()
        process_environment["npm_config_ignore_scripts"] = "true"
        process_environment["npm_config_audit"] = "false"
        process_environment["npm_config_fund"] = "false"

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
                    error_message="Node.js dependency installation failed.",
                    dependency_path=(
                        str(dependency_path)
                        if dependency_path.is_dir()
                        else None
                    ),
                )

            if not dependency_path.is_dir():
                return result(
                    success=False,
                    exit_code=completed.returncode,
                    error_message=(
                        "npm completed successfully but node_modules "
                        "was not created."
                    ),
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
                error_message=(
                    f"Node.js dependency installation exceeded "
                    f"{timeout} seconds."
                ),
                dependency_path=(
                    str(dependency_path)
                    if dependency_path.is_dir()
                    else None
                ),
            )

        except OSError as exc:
            return result(
                success=False,
                error_message=f"Could not execute npm: {exc}",
                dependency_path=(
                    str(dependency_path)
                    if dependency_path.is_dir()
                    else None
                ),
            )