from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..applications.enums import RuntimeType


@dataclass(frozen=True, slots=True)
class EnvironmentResult:
    runtime: RuntimeType
    created: bool
    environment_path: str | None
    executable: str | None
    dependency_path: str | None
    isolated: bool
    reason: str


class EnvironmentAdapter(ABC):
    """Base interface for runtime environment preparation."""

    runtime_type: RuntimeType

    @abstractmethod
    def prepare(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        """Prepare an application's isolated environment."""
        raise NotImplementedError

    @abstractmethod
    def inspect(
        self,
        application_path: Path,
        environment_path: Path,
    ) -> EnvironmentResult:
        """Inspect an application's existing environment."""
        raise NotImplementedError