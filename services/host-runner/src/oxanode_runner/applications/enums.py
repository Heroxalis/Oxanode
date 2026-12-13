from enum import StrEnum

class RuntimeType(StrEnum):
    NODEJS = "nodejs"
    PYTHON = "python"
    UNKNOWN = "unknown"
    
class ApplicationStatus(StrEnum):
    PENDING = "pending"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    INSTALLING = "installing"
    
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING ="stopping"
    
    CRASHED = "crashed"
    FAILED = "failed"