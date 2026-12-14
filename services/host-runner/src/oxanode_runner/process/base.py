from __future__ import annotations

from abc import ABC, abstractmethod

from .models import ProcessLaunchSpec, ProcessRecord


class ProcessAdapter(ABC):

    @abstractmethod
    def start(self, spec: ProcessLaunchSpec) -> ProcessRecord:
        """Start an application process."""
        raise NotImplementedError

    @abstractmethod
    def stop(
        self,
        application_id: str,
        timeout: float = 10.0,
    ) -> ProcessRecord:
        """Stop a running application process."""
        raise NotImplementedError

    @abstractmethod
    def inspect(self, application_id: str) -> ProcessRecord | None:
        """Inspect a managed application process."""
        raise NotImplementedError

    @abstractmethod
    def is_running(self, application_id: str) -> bool:
        """Check whether an application process is running."""
        raise NotImplementedError
