from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..applications.enums import RuntimeType


@dataclass(frozen=True, slots=True)
class RuntimeDetection:
    runtime: RuntimeType
    detected: bool
    confidence: float
    manifest: str | None = None
    entrypoint: str | None = None
    startup_command: str | None = None
    install_command: str | None = None
    reason: str | None = None


class RuntimeAdapter(ABC):
    """Base interface for application runtime adapters."""

    runtime_type: RuntimeType

    @abstractmethod
    def detect(self, application_path: Path) -> RuntimeDetection:
        """Inspect an application directory without executing code."""
        raise NotImplementedError
