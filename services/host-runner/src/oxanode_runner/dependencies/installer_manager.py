from __future__ import annotations

from pathlib import Path

from ..applications.enums import RuntimeType
from .installer import InstallationResult
from .nodejs_installer import NodeJSDependencyInstaller
from .python_installer import PythonDependencyInstaller


class InstallerManager:
    def __init__(self) -> None:
        self.installers = {
            RuntimeType.PYTHON: PythonDependencyInstaller(),
            RuntimeType.NODEJS: NodeJSDependencyInstaller(),
        }

    def install(
        self,
        runtime: RuntimeType,
        application_path: Path,
        environment_path: Path | None = None,
        timeout: float = 600.0,
    ) -> InstallationResult:
        try:
            runtime = RuntimeType(runtime)
        except ValueError as exc:
            raise ValueError(
                f"Unsupported application runtime: {runtime}"
            ) from exc

        installer = self.installers.get(runtime)

        if installer is None:
            raise ValueError(
                f"No dependency installer registered for: {runtime.value}"
            )

        return installer.install(
            application_path=Path(application_path),
            environment_path=(
                Path(environment_path)
                if environment_path is not None
                else None
            ),
            timeout=timeout,
        )
