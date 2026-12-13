from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..applications.enums import RuntimeType
from .base import RuntimeDetection
from .nodejs import NodeJSRuntime
from .python import PythonRuntime


@dataclass(frozen=True, slots=True)
class RuntimeDetectionReport:
    application_path: str
    runtime: RuntimeType
    detected: bool
    ambiguous: bool
    candidates: tuple[RuntimeDetection, ...]
    selected: RuntimeDetection | None
    reason: str


class RuntimeDetector:
    """
    Detects supported application runtimes.

    Detection only inspects project files. It never executes
    application code or installs dependencies.
    """

    def __init__(self) -> None:
        self.adapters = (
            NodeJSRuntime(),
            PythonRuntime(),
        )

    def detect(
        self,
        application_path: str | Path,
    ) -> RuntimeDetectionReport:
        root = Path(application_path).expanduser().resolve()

        if not root.exists() or not root.is_dir():
            raise ValueError(
                f"Application directory does not exist: {root}"
            )

        if root.is_symlink():
            raise ValueError(
                "Application directory cannot be a symbolic link."
            )

        candidates = tuple(
            adapter.detect(root)
            for adapter in self.adapters
        )

        detected = tuple(
            result
            for result in candidates
            if result.detected
        )

        if len(detected) > 1:
            return RuntimeDetectionReport(
                application_path=str(root),
                runtime=RuntimeType.UNKNOWN,
                detected=False,
                ambiguous=True,
                candidates=candidates,
                selected=None,
                reason=(
                    "Multiple supported runtimes were detected. "
                    "Explicit runtime selection is required."
                ),
            )

        if len(detected) == 1:
            selected = detected[0]

            return RuntimeDetectionReport(
                application_path=str(root),
                runtime=selected.runtime,
                detected=True,
                ambiguous=False,
                candidates=candidates,
                selected=selected,
                reason=selected.reason or "Runtime detected.",
            )

        return RuntimeDetectionReport(
            application_path=str(root),
            runtime=RuntimeType.UNKNOWN,
            detected=False,
            ambiguous=False,
            candidates=candidates,
            selected=None,
            reason="No supported application runtime was detected.",
        )