from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..applications.enums import RuntimeType

@dataclass(frozen=True, slots=True)
class InstallationResult:
    runtime: RuntimeType
    success: bool
    command: tuple[str, ...]
    exit_code: int | None
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool
    error_message: str | None
    dependency_path: str | None
    
class DependencyInstaller(ABC):
    runtime_type: RuntimeType
    
    @abstractmethod
    def install(
        self,
        application_path: Path,
        environment_path: Path | None,
        timeout: float = 600.0,
    ) -> InstallationResult:
        """Install application dependencies."""
        raise NotImplementedError