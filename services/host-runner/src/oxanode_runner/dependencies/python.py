from __future__ import annotations

import os
import shutil
import sys
import venv

from pathlib import Path

from ..applications.enums import RuntimeType
from .base import EnvironmentAdapter, EnvironmentResult


class PythonEnvironment(EnvironmentAdapter):
    runtime_type = RuntimeType.PYTHON

    def __init__(self, python_executable: str | None = None):
        self.python_executable = (
            shutil.which(python_executable)
            if python_executable
            else sys.executable
        )

        if not self.python_executable:
            raise RuntimeError("Python interpreter was not found.")

    def prepare(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        application_path = Path(application_path).expanduser()
        environment_path = Path(environment_path).expanduser()

        # Reject symlinks before resolving paths.
        self._validate_application(application_path)
        self._validate_environment_path(environment_path)

        application_path = application_path.resolve()
        environment_path = environment_path.absolute()

        if environment_path.exists() or environment_path.is_symlink():
            raise FileExistsError(
                f"Environment already exists: {environment_path}"
            )

        environment_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:
            builder = venv.EnvBuilder(
                system_site_packages=False,
                clear=False,
                symlinks=os.name != "nt",
                with_pip=True,
                upgrade=False,
            )

            builder.create(environment_path)

            python_path = self._python_path(environment_path)
            pip_path = self._pip_path(environment_path)
            site_packages = self._site_packages_path(
                environment_path
            )

            if not python_path.is_file():
                raise RuntimeError(
                    "Python environment is missing its interpreter."
                )

            if not pip_path.is_file():
                raise RuntimeError(
                    "Python environment is missing pip."
                )

            if not site_packages.is_dir():
                raise RuntimeError(
                    "Python environment is missing site-packages."
                )

            if not (environment_path / "pyvenv.cfg").is_file():
                raise RuntimeError(
                    "Python environment configuration is missing."
                )

            return EnvironmentResult(
                runtime=self.runtime_type,
                created=True,
                environment_path=str(environment_path),
                executable=str(python_path),
                dependency_path=str(site_packages),
                isolated=True,
                reason=(
                    "Python virtual environment created successfully."
                ),
            )

        except Exception:
            if environment_path.exists():
                shutil.rmtree(
                    environment_path,
                    ignore_errors=True,
                )
            raise

    def inspect(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        application_path = Path(application_path).expanduser()
        environment_path = Path(environment_path).expanduser()

        self._validate_application(application_path)

        if environment_path.is_symlink():
            raise ValueError(
                "Python environment cannot be a symbolic link."
            )

        application_path = application_path.resolve()
        environment_path = environment_path.resolve()

        if not environment_path.is_dir():
            raise FileNotFoundError(
                f"Python environment does not exist: {environment_path}"
            )

        python_path = self._python_path(environment_path)
        pip_path = self._pip_path(environment_path)
        config_path = environment_path / "pyvenv.cfg"

        if not config_path.is_file():
            raise ValueError(
                "Directory is not a recognized Python virtual environment."
            )

        if not python_path.is_file():
            raise FileNotFoundError(
                f"Python environment is missing its interpreter: "
                f"{python_path}"
            )

        if not pip_path.is_file():
            raise FileNotFoundError(
                f"Python environment is missing pip: {pip_path}"
            )

        site_packages = self._site_packages_path(environment_path)

        if not site_packages.is_dir():
            raise FileNotFoundError(
                "Python environment is missing site-packages."
            )

        return EnvironmentResult(
            runtime=self.runtime_type,
            created=False,
            environment_path=str(environment_path),
            executable=str(python_path),
            dependency_path=str(site_packages),
            isolated=True,
            reason="Existing Python virtual environment verified.",
        )

    @staticmethod
    def _validate_application(application_path: Path) -> None:
        if application_path.is_symlink():
            raise ValueError(
                "Application directory cannot be a symbolic link."
            )

        if not application_path.is_dir():
            raise FileNotFoundError(
                f"Application directory does not exist: "
                f"{application_path}"
            )

    @staticmethod
    def _validate_environment_path(environment_path: Path) -> None:
        if environment_path.name in ("", ".", ".."):
            raise ValueError("Invalid environment directory.")

        if environment_path.is_symlink():
            raise ValueError(
                "Environment destination cannot be a symbolic link."
            )

    @staticmethod
    def _python_path(environment_path: Path) -> Path:
        if os.name == "nt":
            return environment_path / "Scripts" / "python.exe"

        return environment_path / "bin" / "python"

    @staticmethod
    def _pip_path(environment_path: Path) -> Path:
        if os.name == "nt":
            return environment_path / "Scripts" / "pip.exe"

        return environment_path / "bin" / "pip"

    @staticmethod
    def _site_packages_path(environment_path: Path) -> Path:
        if os.name == "nt":
            return environment_path / "Lib" / "site-packages"

        matches = sorted(
            (environment_path / "lib").glob(
                "python*/site-packages"
            )
        )

        if not matches:
            raise RuntimeError(
                "Python environment has no site-packages directory."
            )

        return matches[0]
