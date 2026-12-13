from __future__ import annotations

from pathlib import Path

from ..applications.enums import RuntimeType
from .base import EnvironmentResult
from .nodejs import NodeJSEnvironment
from .python import PythonEnvironment

class EnvironmentManager:
    """
    Coordinates isolated environment preparation and inspection.
    """

    def __init__(self) -> None:
        self.adapters = {
            RuntimeType.NODEJS: NodeJSEnvironment(),
            RuntimeType.PYTHON: PythonEnvironment(),
        }

    def prepare(
        self,
        runtime: RuntimeType,
        application_path: str | Path,
        environment_path: str | Path,
    ) -> EnvironmentResult:
        runtime = RuntimeType(runtime)

        adapter = self._get_adapter(runtime)

        return adapter.prepare(
            Path(application_path),
            Path(environment_path),
        )

    def inspect(
        self,
        runtime: RuntimeType,
        application_path: str | Path,
        environment_path: str | Path,
    ) -> EnvironmentResult:
        runtime = RuntimeType(runtime)

        adapter = self._get_adapter(runtime)

        return adapter.inspect(
            Path(application_path),
            Path(environment_path),
        )

    def _get_adapter(self, runtime: RuntimeType):
        adapter = self.adapters.get(runtime)

        if adapter is None:
            raise ValueError(
                f"Unsupported runtime: {runtime.value}"
            )

        return adapter