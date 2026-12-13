from __future__ import annotations

import shutil

from pathlib import Path

from ..applications.enums import RuntimeType
from .base import EnvironmentAdapter, EnvironmentResult


class NodeJSEnvironment(EnvironmentAdapter):
    runtime_type = RuntimeType.NODEJS

    def __init__(self):
        self.node_executable = shutil.which("node")
        self.npm_executable = shutil.which("npm")

    def _validate_runtime(self) -> None:
        if not self.node_executable:
            raise RuntimeError("Node.js is not installed or not in PATH.")

        if not self.npm_executable:
            raise RuntimeError("npm is not installed or not in PATH.")

    @staticmethod
    def _validate_application(application_path: Path) -> Path:
        application_path = Path(application_path).expanduser()

        if application_path.is_symlink():
            raise ValueError(
                "Application directory cannot be a symbolic link."
            )

        if not application_path.is_dir():
            raise FileNotFoundError(
                f"Application directory does not exist: "
                f"{application_path}"
            )

        application_path = application_path.resolve(strict=True)

        manifest = application_path / "package.json"

        if manifest.is_symlink() or not manifest.is_file():
            raise FileNotFoundError(
                "Node.js application requires a regular package.json."
            )

        return application_path

    @staticmethod
    def _dependency_path(application_path: Path) -> Path:
        dependency_path = application_path / "node_modules"

        if dependency_path.is_symlink():
            raise ValueError(
                "node_modules cannot be a symbolic link."
            )

        return dependency_path

    def prepare(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        application_path = self._validate_application(application_path)
        self._validate_runtime()

        # Node.js dependencies are isolated inside each application's
        # own node_modules directory. No separate environment is needed.
        dependency_path = self._dependency_path(application_path)

        if dependency_path.exists():
            if not dependency_path.is_dir():
                raise ValueError(
                    "node_modules exists but is not a directory."
                )

            created = False
            reason = (
                "Existing local Node.js dependency directory verified."
            )

        else:
            dependency_path.mkdir(
                mode=0o755,
                parents=False,
                exist_ok=False,
            )

            created = True
            reason = "Local Node.js dependency directory created."

        return EnvironmentResult(
            runtime=self.runtime_type,
            created=created,
            environment_path=None,
            executable=self.node_executable,
            dependency_path=str(dependency_path),
            isolated=True,
            reason=reason,
        )

    def inspect(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        application_path = self._validate_application(application_path)
        self._validate_runtime()

        dependency_path = self._dependency_path(application_path)

        if not dependency_path.is_dir():
            raise FileNotFoundError(
                "Local Node.js dependency directory does not exist."
            )

        return EnvironmentResult(
            runtime=self.runtime_type,
            created=False,
            environment_path=None,
            executable=self.node_executable,
            dependency_path=str(dependency_path),
            isolated=True,
            reason="Existing local Node.js dependency directory verified.",
        )