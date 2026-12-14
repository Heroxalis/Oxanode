from dataclasses import dataclass
from datetime import datetime

from .enums import ApplicationStatus, RuntimeType

@dataclass(frozen=True, slots=True)
class ApplicationRecord:
    id: str
    name: str
    runtime: RuntimeType
    status: ApplicationStatus
    
    root_path: str | None = None
    environment_path: str | None = None
    entrypoint: str | None = None
    startup_command: str | None = None
    
    process_created_at: float | None = None
    process_executable: str | None = None
    process_working_directory: str | None = None
    
    port: int | None = None
    pid: int | None = None
    
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_started_at: datetime | None = None
    
    error_message: str | None = None